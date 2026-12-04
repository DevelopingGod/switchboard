"""Local images (M5a, ADR 0025): install, check and run an image-model pack (packs/<id>/model.lock.json).

The runtime is stable-diffusion.cpp's official Windows CUDA build. Under WSL, `sd-cli.exe` runs through
interop **once per generation** and exits: there is no server, no port and nothing resident. Everything
lives on the Windows side (`%LOCALAPPDATA%\\Switchboard\\models\\<id>\\<version>\\`), where the exe reads
it at disk speed; files are made read-only after install (on a Windows drive that sets the read-only
attribute).

Integrity: every download is checked against the lock's sha256 (streamed, never held in memory); the exe
and DLLs are checked against their hashes before **every** run (they are code; see the hash cache below);
weights (data, 5 GB) are hashed as they download, size-checked before every run and re-hashed by `verify`.

Only one generation runs at a time (the GPU has 4 GB). Prompts go through a file (`--prompt-file`), never the
command line, and image metadata is off, so a prompt never appears in a process list or inside a PNG.
Output lands in a per-run Windows temp folder, is copied into the data folder (0700/0600) for the router,
and the temp folder is deleted.

Stdlib only, like the rest of hostprobe.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path

LOCK_NAME = "model.lock.json"
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
CMD_EXE = "/mnt/c/Windows/System32/cmd.exe"
TASKKILL = "/mnt/c/Windows/System32/taskkill.exe"
INTEROP = Path("/proc/sys/fs/binfmt_misc/WSLInterop")
WSLPATH = "/usr/bin/wslpath"
NVIDIA_SMI_DIRS = ["/usr/lib/wsl/lib", "/usr/bin", "/usr/local/bin"]
DISK_MARGIN = 1 << 30  # keep 1 GB free after an install
CHUNK = 1 << 20
MAX_PROMPT = 2000
WINDOWS_ONLY = "Local images: Windows only for now (WSL with an NVIDIA GPU). Cloud images still work."


class ImageError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


# --- where things are ---------------------------------------------------------------------------------------
def src_root() -> Path:
    return Path(os.environ.get("SWITCHBOARD_PACKS_DIR") or Path(__file__).resolve().parents[2] / "packs")


def data_root() -> Path:
    return Path(os.environ.get("SWITCHBOARD_DATA_DIR") or Path.home() / ".switchboard" / "data")


_win_root: Path | None = None


def windows_root() -> Path:
    """`%LOCALAPPDATA%\\Switchboard` as a WSL path. SWITCHBOARD_WIN_ROOT overrides it (tests)."""
    global _win_root
    if os.environ.get("SWITCHBOARD_WIN_ROOT"):
        return Path(os.environ["SWITCHBOARD_WIN_ROOT"])
    if _win_root is None:
        out = subprocess.run(  # noqa: S603 - fixed argv, no shell input
            [CMD_EXE, "/d", "/c", "echo %LOCALAPPDATA%"],
            cwd="/mnt/c",
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        ).stdout.strip()
        if not re.fullmatch(r"[A-Za-z]:\\[^\r\n%]+", out):
            raise ImageError(503, "couldn't find your Windows app-data folder (%LOCALAPPDATA%)")
        _win_root = Path(to_wsl(out)) / "Switchboard"
    return _win_root


def _wslpath(flag: str, value: str) -> str:
    argv = [WSLPATH, flag, value]  # fixed program; the value is one argument, never a shell
    return subprocess.run(argv, capture_output=True, text=True, timeout=10, check=True).stdout.strip()  # noqa: S603


def to_wsl(win: str) -> str:
    return _wslpath("-u", win)


def to_win(path: Path) -> str:
    if os.environ.get("SWITCHBOARD_WIN_ROOT"):  # tests: no Windows
        return str(path)
    return _wslpath("-w", str(path))


def support() -> str | None:
    """None when local images can run here, else the plain reason."""
    if os.environ.get("SWITCHBOARD_WIN_ROOT"):
        return None
    if not INTEROP.exists() or not Path(CMD_EXE).exists():
        return WINDOWS_ONLY
    if not any(Path(d, "nvidia-smi").exists() for d in NVIDIA_SMI_DIRS):
        return "Local images need an NVIDIA GPU (none found). Cloud images still work."
    return None


# --- the lock -----------------------------------------------------------------------------------------------
def list_locks() -> list[str]:
    root = src_root()
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if ID_RE.fullmatch(p.name) and (p / LOCK_NAME).is_file())


def load_lock(pack_id: object) -> dict:
    if not isinstance(pack_id, str) or not ID_RE.fullmatch(pack_id):
        raise ImageError(400, "invalid model id")
    try:
        lock = json.loads((src_root() / pack_id / LOCK_NAME).read_text())
    except FileNotFoundError:
        raise ImageError(404, "unknown image model") from None
    except ValueError:
        raise ImageError(500, f"{pack_id}'s lock is not valid JSON") from None
    if lock.get("lock_version") != 1 or lock.get("kind") != "image-model" or lock.get("id") != pack_id:
        raise ImageError(500, f"{pack_id}'s lock is not a version-1 image-model lock")
    if not re.fullmatch(r"[\w.-]{1,40}", str(lock.get("version", ""))):
        raise ImageError(500, f"{pack_id}'s lock has an invalid version")
    for f in [*lock["files"], *[{"name": n} for r in lock["runtime"] for n in r["members"]]]:
        if not re.fullmatch(r"[\w.-]{1,120}", f["name"]):
            raise ImageError(500, f"{pack_id}'s lock names an invalid file")
    return lock


def total_bytes(lock: dict) -> int:
    return sum(r["size"] for r in lock["runtime"]) + sum(f["size"] for f in lock["files"])


def installed_bytes(lock: dict) -> int:
    return sum(m["size"] for r in lock["runtime"] for m in r["members"].values()) + sum(
        f["size"] for f in lock["files"]
    )


def version_dir(lock: dict) -> Path:
    return windows_root() / "models" / lock["id"] / lock["version"]


def bin_dir(lock: dict) -> Path:
    return version_dir(lock) / "bin"


def weights_dir(lock: dict) -> Path:
    return version_dir(lock) / "weights"


def free_bytes(path: Path) -> int:
    p = path
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free


# --- status -------------------------------------------------------------------------------------------------
def _sha256(p: Path, h_cb: Callable[[int], None] | None = None) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
            if h_cb:
                h_cb(len(chunk))
    return h.hexdigest()


def status(pack_id: str, full: bool = False) -> dict:
    lock = load_lock(pack_id)
    reason = support()
    base = {
        "id": lock["id"],
        "name": lock["name"],
        "summary": lock.get("summary", ""),
        "version": lock["version"],
        "supported": reason is None,
        "reason": reason,
        "download_bytes": total_bytes(lock),
        "disk_bytes": installed_bytes(lock),
        "files": [
            {
                "name": f["name"],
                "role": f["role"],
                "size": f["size"],
                "licence": f["licence"],
                "source": f["source"],
            }
            for f in lock["files"]
        ]
        + [
            {
                "name": r["name"],
                "role": "runtime",
                "size": r["size"],
                "licence": r["licence"],
                "source": r["url"],
            }
            for r in lock["runtime"]
        ],
        "installed": False,
        "problem": None,
    }
    if reason:
        return base
    vdir = version_dir(lock)
    base["location"] = to_win(vdir) if vdir.exists() else None
    base["free_bytes"] = free_bytes(vdir)
    if not vdir.exists():
        return base
    problem = check(lock, hash_code=full, hash_weights=full)
    base["installed"] = problem is None
    base["problem"] = problem
    return base


# Verified hashes, keyed on (path, size, mtime): a file that hasn't changed since it was hashed isn't
# re-read (the code is 1.2 GB on a Windows drive; re-reading it would add seconds to every image). Any change
# to size or mtime, or a day passing, means a full re-hash before the next run.
_verified: dict[tuple[str, int, int], float] = {}
VERIFY_TTL_S = 24 * 3600


def _hash_ok(p: Path, sha256: str) -> bool:
    st = p.stat()
    key = (str(p), st.st_size, st.st_mtime_ns)
    if time.monotonic() - _verified.get(key, -1e12) < VERIFY_TTL_S:
        return True
    ok = _sha256(p) == sha256
    if ok:
        _verified[key] = time.monotonic()
    return ok


def check(lock: dict, hash_code: bool = True, hash_weights: bool = False) -> str | None:
    """None when the install matches the lock. Code (exe, DLLs) is hashed when `hash_code` (every run, through
    the cache above); weights are size-checked, and hashed when `hash_weights` (Verify)."""
    b, w = bin_dir(lock), weights_dir(lock)
    for r in lock["runtime"]:
        for name, m in r["members"].items():
            p = b / name
            if not p.is_file() or p.is_symlink():
                return f"{name} is missing; install again"
            if p.stat().st_size != m["size"]:
                return f"{name} has the wrong size; remove and install again"
            if hash_code and not _hash_ok(p, m["sha256"]):
                return f"{name} doesn't match the lock; remove and install again"
    for f in lock["files"]:
        p = w / f["name"]
        if not p.is_file() or p.is_symlink():
            return f"{f['name']} is missing; install again"
        if p.stat().st_size != f["size"]:
            return f"{f['name']} has the wrong size; remove and install again"
        if hash_weights and not _hash_ok(p, f["sha256"]):
            return f"{f['name']} doesn't match the lock; remove and install again"
    return None


# --- install / remove ---------------------------------------------------------------------------------------
def _fetch_to(url: str, dest: Path, sha256: str, size: int, progress: Callable[[int], None]) -> None:
    """Stream `url` into `dest.part`, hashing as it goes; rename only when size and sha256 match."""
    if not url.startswith("https://"):
        raise ImageError(500, "the lock has a non-https URL")
    part = dest.with_name(dest.name + ".part")
    h, n = hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={"User-Agent": "switchboard-hostprobe"})  # noqa: S310 - https
    try:
        r = urllib.request.urlopen(req, timeout=60)  # noqa: S310 - https checked above
        with r, part.open("wb") as out:
            while chunk := r.read(CHUNK):
                n += len(chunk)
                if n > size:
                    raise ImageError(409, f"{dest.name} is bigger than the lock says")
                h.update(chunk)
                out.write(chunk)
                progress(len(chunk))
    except OSError as e:
        part.unlink(missing_ok=True)
        raise ImageError(502, f"download of {dest.name} failed ({type(e).__name__}); try again") from None
    except ImageError:
        part.unlink(missing_ok=True)
        raise
    if n != size or h.hexdigest() != sha256:
        part.unlink(missing_ok=True)
        raise ImageError(409, f"{dest.name}: sha256 doesn't match the lock; nothing was kept")
    os.replace(part, dest)


def _readonly(p: Path) -> None:
    p.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)


def install(
    pack_id: str,
    log: Callable[[str], None],
    progress: Callable[[int, int], None],
    cancelled: Callable[[], bool] = lambda: False,
) -> dict:
    lock = load_lock(pack_id)
    if reason := support():
        raise ImageError(409, reason)
    vdir = version_dir(lock)
    need = installed_bytes(lock) + max(r["size"] for r in lock["runtime"]) + DISK_MARGIN
    if (free := free_bytes(vdir)) < need:
        raise ImageError(
            507, f"not enough free disk: {need / 1e9:.1f} GB needed, {free / 1e9:.1f} GB free on that drive"
        )
    total, done = total_bytes(lock), 0
    b, w, tmp = bin_dir(lock), weights_dir(lock), vdir / "download"
    for d in (b, w, tmp):
        d.mkdir(parents=True, exist_ok=True)

    def step(n: int) -> None:
        nonlocal done
        done += n
        progress(done, total)
        if cancelled():
            raise ImageError(499, "install cancelled")

    try:
        for f in lock["files"]:
            dest = w / f["name"]
            if dest.is_file() and dest.stat().st_size == f["size"] and _hash_ok(dest, f["sha256"]):
                log(f"{f['name']}: already here, sha256 matches the lock")
                step(f["size"])
                continue
            if dest.exists():
                dest.chmod(0o644)
                dest.unlink()
            log(f"Downloading {f['name']} ({f['size'] / 1e9:.2f} GB, {f['licence']})")
            _fetch_to(f["url"], dest, f["sha256"], f["size"], step)
            _readonly(dest)
            log(f"{f['name']}: sha256 matches the lock")
        for r in lock["runtime"]:
            z = tmp / r["name"]
            if z.is_file() and z.stat().st_size == r["size"] and _sha256(z) == r["sha256"]:
                log(f"{r['name']}: already here, sha256 matches the lock")
                step(r["size"])
            else:
                log(f"Downloading {r['name']} ({r['size'] / 1e6:.0f} MB, {r['licence']})")
                _fetch_to(r["url"], z, r["sha256"], r["size"], step)
                log(f"{r['name']}: sha256 matches the lock")
            _extract(z, r["members"], b)
            z.unlink()
            log(f"{len(r['members'])} files taken out of {r['name']}, each matching the lock")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if problem := check(lock, hash_code=True, hash_weights=False):  # weights were hashed as they arrived
        raise ImageError(409, problem)
    log(f"Installed {lock['name']} at {to_win(vdir)}")
    return status(pack_id)


def _extract(z: Path, members: dict[str, dict], dest: Path) -> None:
    try:
        with zipfile.ZipFile(z) as zf:
            for name, m in members.items():
                info = zf.getinfo(name)
                if info.file_size != m["size"]:
                    raise ImageError(409, f"{name} in {z.name} has the wrong size")
                out = dest / name
                if out.exists():
                    out.chmod(0o644)
                    out.unlink()
                h = hashlib.sha256()
                with zf.open(info) as src, out.open("wb") as o:
                    while chunk := src.read(CHUNK):
                        h.update(chunk)
                        o.write(chunk)
                if h.hexdigest() != m["sha256"]:
                    out.unlink()
                    raise ImageError(409, f"{name} in {z.name} doesn't match the lock")
                _readonly(out)
    except KeyError:
        raise ImageError(409, f"{z.name} is missing a file the lock names") from None
    except zipfile.BadZipFile:
        raise ImageError(409, f"{z.name} is not a readable archive") from None


def remove(pack_id: str) -> dict:
    """Delete every installed version of the pack. Nothing installed = success."""
    lock = load_lock(pack_id)
    if support():
        return {"id": pack_id, "removed": False}
    root = windows_root() / "models" / lock["id"]
    if not root.exists():
        return {"id": pack_id, "removed": False}
    for p in sorted(root.rglob("*"), reverse=True):
        if p.is_file() or p.is_symlink():
            p.chmod(0o644)
            p.unlink()
        elif p.is_dir():
            p.rmdir()
    root.rmdir()
    return {"id": pack_id, "removed": True}


# --- generate -----------------------------------------------------------------------------------------------
def media_incoming() -> Path:
    d = data_root() / "media" / "incoming"
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    return d


def check_request(body: dict) -> dict:
    prompt = body.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT:
        raise ImageError(400, f"prompt must be 1-{MAX_PROMPT} characters")
    out = {"prompt": prompt}
    for k, lo, hi in (("width", 256, 1024), ("height", 256, 1024), ("count", 1, 4), ("steps", 1, 8)):
        v = body.get(k)
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            raise ImageError(400, f"{k} must be a whole number {lo}-{hi}")
        out[k] = v
    if out["width"] % 16 or out["height"] % 16:
        raise ImageError(400, "width and height must be multiples of 16")
    seed = body.get("seed")
    if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed < 2**31):
        raise ImageError(400, "seed must be 0-2147483647")
    out["seed"] = seed if seed is not None else secrets.randbelow(2**31)
    return out


class VramSampler:
    """Peak GPU memory used during a run (nvidia-smi, every 500 ms). None when there is no nvidia-smi."""

    def __init__(self) -> None:
        self.peak: int | None = None
        self.idle: int | None = None
        self.proc: subprocess.Popen | None = None
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        smi = next(
            (str(Path(d, "nvidia-smi")) for d in NVIDIA_SMI_DIRS if Path(d, "nvidia-smi").exists()), None
        )
        if not smi:
            return
        self.proc = subprocess.Popen(  # noqa: S603 - nvidia-smi, fixed query
            [smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits", "-lms", "500"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self) -> None:
        assert self.proc and self.proc.stdout
        for line in self.proc.stdout:
            try:
                v = int(line.strip().split()[0])
            except (ValueError, IndexError):
                continue
            self.idle = v if self.idle is None else self.idle
            self.peak = v if self.peak is None else max(self.peak, v)

    def stop(self) -> None:
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
            if self.thread:
                self.thread.join(timeout=5)
            if self.proc.stdout:
                self.proc.stdout.close()


def _kill_tree(proc: subprocess.Popen, exe: str) -> None:
    """Killing the interop stub doesn't always stop the Windows process: also end it by image name. Only one
    generation runs at a time, so the only sd-cli.exe is ours."""
    proc.kill()
    if Path(TASKKILL).exists() and not os.environ.get("SWITCHBOARD_WIN_ROOT"):
        subprocess.run([TASKKILL, "/F", "/T", "/IM", exe], capture_output=True, timeout=15, check=False)  # noqa: S603


def generate(
    pack_id: str,
    body: dict,
    run_id: str,
    log: Callable[[str], None],
    cancelled: Callable[[], bool] = lambda: False,
    runner: Callable[..., subprocess.Popen] = subprocess.Popen,
) -> dict:
    req = check_request(body)
    lock = load_lock(pack_id)
    if reason := support():
        raise ImageError(409, reason)
    if problem := check(lock):  # the exe and every DLL match the lock before it runs (hash cache above)
        raise ImageError(409, problem)
    run = lock["run"]
    tmp = windows_root() / "tmp" / run_id
    tmp.mkdir(parents=True, exist_ok=True)
    out_dir = media_incoming() / run_id
    vram = VramSampler()
    t0 = time.monotonic()
    try:
        (tmp / "prompt.txt").write_text(req["prompt"], encoding="utf-8")
        argv = ["./sd-cli.exe"]
        for f in lock["files"]:
            argv += [f["flag"], to_win(weights_dir(lock) / f["name"])]
        argv += ["--prompt-file", to_win(tmp / "prompt.txt"), "--steps", str(req["steps"])]
        argv += ["-W", str(req["width"]), "-H", str(req["height"]), "-s", str(req["seed"])]
        argv += ["-b", str(req["count"]), "-o", to_win(tmp / "image_%d.png"), "--output-begin-idx", "1"]
        argv += [str(a) for a in run.get("args", [])]
        log(f"Generating {req['count']} image(s) at {req['width']}x{req['height']}, {req['steps']} steps")
        vram.start()
        proc = runner(
            argv,
            cwd=str(bin_dir(lock)),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            errors="replace",
        )
        tail: list[str] = []
        timer = threading.Timer(float(run.get("timeout_s", 600)), lambda: _kill_tree(proc, "sd-cli.exe"))
        timer.start()
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                tail = (tail + [line.rstrip()])[-20:]
                if cancelled():
                    _kill_tree(proc, "sd-cli.exe")
                    break
            code = proc.wait()
        finally:
            timer.cancel()
        seconds = round(time.monotonic() - t0, 1)
        if cancelled():
            raise ImageError(499, "generation cancelled")
        images = sorted(tmp.glob("image_*.png"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
        if code != 0 or len(images) != req["count"]:
            why = next(
                (t for t in reversed(tail) if "error" in t.lower() or "out of memory" in t.lower()), None
            )
            if seconds >= float(run.get("timeout_s", 600)):
                why = f"it took longer than {run.get('timeout_s', 600)} s"
            raise ImageError(502, f"the local image model stopped ({why or f'exit {code}'})")
        out_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        names = []
        for i, img in enumerate(images, 1):
            dest = out_dir / f"{i}.png"
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as o, img.open("rb") as src:
                shutil.copyfileobj(src, o)
            names.append(dest.name)
        return {
            "run_id": run_id,
            "files": names,
            "width": req["width"],
            "height": req["height"],
            "seed": req["seed"],
            "steps": req["steps"],
            "seconds": seconds,
            "vram_peak_mb": vram.peak,
            "vram_before_mb": vram.idle,
            "model": lock["id"],
            "version": lock["version"],
        }
    finally:
        vram.stop()
        shutil.rmtree(tmp, ignore_errors=True)


def sweep_incoming(max_age_s: float = 3600, now: float | None = None) -> int:
    """Output folders the router never collected (it crashed mid-run) are removed after an hour."""
    root = data_root() / "media" / "incoming"
    if not root.is_dir():
        return 0
    now, n = now or time.time(), 0
    for d in root.iterdir():
        if d.is_dir() and not d.is_symlink() and now - d.stat().st_mtime > max_age_s:
            shutil.rmtree(d, ignore_errors=True)
            n += 1
    return n
