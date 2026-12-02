"""Switchboard runs the project's tests itself (M4.5b, ADR 0024). Stdlib only, like hostprobe.

The agent's word on tests is not evidence: M4.5a-3's job 25 broke `add()` and said "All tests pass". So after
the agent's last run, hostprobe runs the project's own test command and the review shows what happened.

- **A throwaway copy.** The job's worktree (tracked + new files, never git-ignored ones or `.switchboard/`) is
  copied to `~/.switchboard/tests/<slug>-job-<id>-<hex>/src`. Tests can't change the agent's work (no
  `__pycache__` or `.pytest_cache` in the diff), and the copy is deleted afterwards (and swept at start).
- **Your existing installs, never new ones.** The main checkout's git-ignored dependency folders the router
  names (node_modules, .venv) appear in the copy inside the sandbox: an overlay where the original is the
  read-only lower layer (caches the tests write go to a throwaway layer), or a read-only bind where overlayfs
  can't be used. Nothing is installed: if the agent changed a dependency manifest or lockfile, the result says
  so (`deps_changed`) so the review doesn't call a missing package a failure of the agent's code.
- **Locked down.** Inside the launcher's `no-network` mode (or `files-only` when the project opted its tests
  into the network): read-only `/`, host sockets hidden, its own PID namespace, a minimal environment, a time
  limit that kills the whole process group. Where the sandbox isn't available, the run says what it is instead
  ("not isolated on this machine") and the dependency folders aren't linked (they couldn't be kept read-only).

The router decides everything about meaning (passed, failed, 0 tests, the agent's claim); this file only runs
and reports facts.
"""

from __future__ import annotations

import os
import pwd
import re
import secrets
import shutil
import signal
import stat
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

try:  # the account's home, never $HOME (M4.5a-3: anything Paperclip starts carries the agent's HOME)
    ACCOUNT_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)
except KeyError:
    ACCOUNT_HOME = Path.home()

MAX_ARGV = 32
MAX_ARG_CHARS = 400
MAX_TIMEOUT_S = 3600
MAX_OUTPUT_CHARS = 16_000
MAX_OUTPUT_FILE = 64 * 1024 * 1024  # what the run may write to its log before it is cut off
NAME_RE = re.compile(r"(?!\.\.?\Z)[A-Za-z0-9_.][A-Za-z0-9._-]{0,63}")
SANDBOX_LINE = "switchboard-sandbox:"
DEP_LINE_RE = re.compile(r"switchboard-sandbox: dependency folder ([A-Za-z0-9._-]+): (overlay|read-only)")
SETUP_LINE_RE = re.compile(r"switchboard-sandbox: couldn't start the run: (.+)")
EXEC_FAIL_RE = re.compile(r"^unshare: failed to execute ", re.M)
RO_WRITE_RE = re.compile(r"read-only file system|erofs|permission denied|eacces|eperm", re.I)
TOKENISH_RE = re.compile(r"(?:sk-|gsk_|ghp_|xai-|AIza)[A-Za-z0-9_\-]{12,}")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


class TestRunError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def tests_root() -> Path:
    root = ACCOUNT_HOME / ".switchboard" / "tests"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    return root


def remove_tree(path: Path) -> None:
    """rmtree that also clears folders without permissions (overlayfs leaves its `work/work` at mode 0)."""
    if not path.exists() and not path.is_symlink():
        return
    if path.is_dir() and not path.is_symlink():
        for d, dirs, _ in os.walk(path):  # top-down: each folder is opened up before os.walk enters it
            for x in dirs:
                try:
                    os.chmod(os.path.join(d, x), 0o700, follow_symlinks=False)
                except (OSError, NotImplementedError):
                    pass
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


def sweep(active: set[str]) -> int:
    """Remove run folders no running task owns (a hostprobe restart or a kill leaves them)."""
    n = 0
    for d in tests_root().iterdir():
        if d.name not in active:
            remove_tree(d)
            n += 1
    return n


def glob_re(pattern: str) -> re.Pattern:
    """A git-style glob: `**` crosses folders, `*` and `?` don't. A pattern without `/` matches a file name
    in any folder (like .gitignore)."""
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
            continue
        if pattern.startswith("**", i):
            out += ".*"
            i += 2
            continue
        out += "[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c)
        i += 1
    if "/" not in pattern:
        out = "(?:.*/)?" + out
    return re.compile(out + r"\Z")


def matching(paths: list[str], patterns: list[str]) -> list[str]:
    res = [glob_re(p) for p in patterns]
    return [p for p in paths if any(r.match(p) for r in res)]


def check_patterns(value: object, limit: int = 40) -> list[str]:
    if not isinstance(value, list) or len(value) > limit:
        raise TestRunError(400, f"patterns must be a list of at most {limit}")
    out = []
    for p in value:
        if not isinstance(p, str) or not 0 < len(p) <= 200 or p.startswith("/") or ".." in p.split("/"):
            raise TestRunError(400, "invalid pattern")
        out.append(p)
    return out


def check_argv(value: object) -> list[str]:
    if not isinstance(value, list) or not 0 < len(value) <= MAX_ARGV:
        raise TestRunError(400, "the test command must be 1 to 32 words")
    for a in value:
        if not isinstance(a, str) or not 0 < len(a) <= MAX_ARG_CHARS or "\0" in a:
            raise TestRunError(400, "invalid test command")
    return value


def worktree_files(wt: Path, git: Callable) -> list[str]:
    """Tracked + new files of the worktree, never git-ignored ones or the job's `.switchboard/` folder."""
    raw = git(["ls-files", "-co", "--exclude-standard", "-z", "--", ".", ":(exclude).switchboard"], wt)
    return [f for f in raw.split("\0") if f]


def changed_files(wt: Path, base: str, git: Callable) -> list[str]:
    """Every path the job changed against its base: edited, added, deleted, new."""
    tracked = git(["diff", "--name-only", "-z", base, "--", ".", ":(exclude).switchboard"], wt)
    new = git(["ls-files", "--others", "--exclude-standard", "-z", "--", ".", ":(exclude).switchboard"], wt)
    return sorted({f for f in (tracked + "\0" + new).split("\0") if f})


def copy_worktree(wt: Path, dest: Path, files: list[str], max_bytes: int) -> int:
    """Copy the listed files (symlinks as symlinks). Refuses before copying anything when over the cap."""
    total, plan = 0, []
    wt_real = os.path.realpath(wt)
    for f in files:
        src = os.path.join(wt_real, f)
        try:
            st = os.lstat(src)
        except FileNotFoundError:  # deleted in the worktree but still in the index
            continue
        if stat.S_ISREG(st.st_mode):
            total += st.st_size
        elif not stat.S_ISLNK(st.st_mode):
            continue
        plan.append((f, st))
        if total > max_bytes:
            raise TestRunError(
                413, f"the project is too big to copy for a test run (over {max_bytes // 2**20} MB)"
            )
    for f, st in plan:
        target = dest / f
        target.parent.mkdir(parents=True, exist_ok=True)
        if stat.S_ISLNK(st.st_mode):
            os.symlink(os.readlink(os.path.join(wt_real, f)), target)
        else:
            shutil.copy2(os.path.join(wt_real, f), target, follow_symlinks=False)
    return total


def clean(text: str) -> str:
    text = "".join(ch for ch in ANSI_RE.sub("", text) if ch in "\t\n" or ch >= " ")
    return TOKENISH_RE.sub("[redacted]", text)


def read_output(path: Path) -> tuple[str, str]:
    """(the whole log for scanning, capped at its size limit; the tail shown in the review)."""
    with open(path, "rb") as f:
        data = f.read(MAX_OUTPUT_FILE)
    text = clean(data.decode("utf-8", errors="replace"))
    return text, text[-MAX_OUTPUT_CHARS:]


def ro_writes(output: str, names: list[str]) -> list[str]:
    """Linked dependency folders the tests tried and failed to write into (only possible when read-only)."""
    hit = set()
    for line in output.splitlines():
        if RO_WRITE_RE.search(line):
            for n in names:
                if (
                    f"/{n}/" in line
                    or line.lstrip().startswith(f"{n}/")
                    or f"'{n}/" in line
                    or f'"{n}/' in line
                ):
                    hit.add(n)
    return sorted(hit)


def run(
    body: dict,
    wt: Path,
    project: Path,
    git: Callable,
    facts: dict,
    path: list[str],
    run_dir: Path,
    log: Callable[[str], None] = lambda _t: None,
) -> dict:
    """One test run. `facts` is /hw's `sandbox` (with `tests` and `launcher`). Facts, never verdicts."""
    argv = check_argv(body.get("argv"))
    base = body.get("base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{7,64}", base):
        raise TestRunError(400, "invalid base commit")
    network = body.get("network") is True
    timeout = body.get("timeout_s", 600)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 10 <= timeout <= MAX_TIMEOUT_S:
        raise TestRunError(400, "timeout_s must be 10 to 3600")
    max_mb = body.get("max_copy_mb", 500)
    if isinstance(max_mb, bool) or not isinstance(max_mb, int) or not 1 <= max_mb <= 20_000:
        raise TestRunError(400, "max_copy_mb must be 1 to 20000")
    link = body.get("link") or []
    if (
        not isinstance(link, list)
        or len(link) > 10
        or not all(isinstance(n, str) and NAME_RE.fullmatch(n) for n in link)
    ):
        raise TestRunError(400, "link must be up to 10 plain folder names")
    dep_patterns = check_patterns(body.get("dependency_files") or [])

    t0 = time.monotonic()
    result: dict = {
        "argv": argv,
        "network": network,
        "exit_code": None,
        "timed_out": False,
        "output": "",
        "deps_changed": [],
        "deps": [],
        "ro_writes": [],
        "isolation": "none",
        "isolation_reason": None,
        "not_run": None,
        "copy_bytes": 0,
        "duration_ms": 0,
    }
    result["deps_changed"] = matching(changed_files(wt, base, git), dep_patterns)

    src, scratch, home = run_dir / "src", run_dir / "ovl", run_dir / "home"
    for d in (src, scratch, home):
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
    files = worktree_files(wt, git)
    try:
        result["copy_bytes"] = copy_worktree(wt, src, files, max_mb * 2**20)
    except TestRunError as e:
        result["not_run"] = e.message
        return result
    log(f"copied {len(files)} files ({result['copy_bytes'] // 1024} KB)")

    tfacts = facts.get("tests") or {}
    sandboxed = bool(tfacts.get("available")) and bool(facts.get("launcher"))
    deps: list[tuple[str, str]] = []
    if sandboxed:
        for n in link:
            s = project / n
            if (src / n).exists() or s.is_symlink() or not s.is_dir():
                continue
            if not git_ignored(project, n, git):
                continue
            (src / n).mkdir()
            deps.append((str(s.resolve()), n))
    env_path = list(path)
    extra: dict[str, str] = {}
    for _, n in deps:
        if (Path(project / n) / "bin" / "python").exists() or (project / n / "pyvenv.cfg").exists():
            env_path.insert(0, str(src / n / "bin"))
            extra["VIRTUAL_ENV"] = str(src / n)
        if n == "node_modules":
            env_path.insert(0, str(src / n / ".bin"))
    env = {
        "HOME": str(home),
        "PATH": ":".join(env_path),
        "LANG": "C.UTF-8",
        "NO_COLOR": "1",
        "TERM": "dumb",
        "CI": "1",
        "PIP_NO_INDEX": "1",
        "npm_config_offline": "true",
        "npm_config_update_notifier": "false",
        **extra,
    }
    if sandboxed:
        mode = "files-only" if network else "no-network"
        dep_args = [x for s, n in deps for x in ("--dep", f"{s}:{n}")]
        full = [
            *facts["launcher"],
            "run",
            "--worktree",
            str(src),
            "--sandbox",
            mode,
            *dep_args,
            "--scratch",
            str(scratch),
            "--dep-mode",
            "overlay" if tfacts.get("overlay") else "ro",
            "--",
            *argv,
        ]
        result["isolation"] = "sandbox"  # the network setting is reported on its own (`network`)
    else:
        full = list(argv)
        result["isolation_reason"] = (
            tfacts.get("reason") or facts.get("reason") or "the sandbox isn't available"
        )
        prefix = [] if network else netns()
        if prefix:
            full = [*prefix, *argv]
            result["isolation"] = "network-only"
    out_file = run_dir / "output.log"
    with open(out_file, "wb") as out:
        try:
            p = subprocess.Popen(  # noqa: S603 - the project's own test command, confirmed by its owner
                full,
                cwd=str(src),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as e:
            result["not_run"] = f"couldn't start {argv[0]} ({e.strerror or type(e).__name__})"
            return result
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            result["timed_out"] = True
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            code = p.wait()
        result["exit_code"] = None if result["timed_out"] else code
    whole, tail = read_output(out_file)
    result["output"] = tail
    result["duration_ms"] = int((time.monotonic() - t0) * 1000)
    hows = dict(DEP_LINE_RE.findall(whole))
    result["deps"] = [{"name": n, "mode": hows.get(n, "read-only")} for _, n in deps]
    result["ro_writes"] = ro_writes(whole, [n for _, n in deps if hows.get(n) != "overlay"])
    if code in (125, 127) and not result["timed_out"]:
        m = SETUP_LINE_RE.search(whole)
        if m and m.group(1).startswith(f"couldn't start {argv[0]}") or EXEC_FAIL_RE.search(whole):
            result["not_run"] = f"couldn't start {argv[0]} (not found or not runnable on this machine)"
        elif m and sandboxed and code == 125:
            result["not_run"] = f"the sandbox couldn't start: {m.group(1).strip()}"
    if not sandboxed and link:
        present = [n for n in link if (project / n).is_dir()]
        if present:
            result["isolation_reason"] += f"; your {', '.join(present)} weren't linked (they'd be writable)"
    return result


def git_ignored(project: Path, name: str, git: Callable) -> bool:
    try:
        git(["check-ignore", "-q", "--", name], project)
        return True
    except Exception:  # noqa: BLE001 - exit 1 (not ignored) and errors both mean "don't link it"
        return False


_netns: list[str] | None = None


def netns() -> list[str]:
    """`unshare --map-current-user --net` when it works here: no network even without the full sandbox."""
    global _netns
    if _netns is None:
        u = shutil.which("unshare", path="/usr/bin:/bin")
        ok = False
        if u:
            try:
                ok = (
                    subprocess.run(  # noqa: S603 - a fixed argv
                        [u, "--map-current-user", "--net", "true"],
                        capture_output=True,
                        timeout=5,
                        check=False,
                    ).returncode
                    == 0
                )
            except (OSError, subprocess.TimeoutExpired):
                ok = False
        _netns = [u, "--map-current-user", "--net"] if ok and u else []
    return _netns


def new_run_dir(slug: str, job_id: int) -> Path:
    d = tests_root() / f"{slug}-job-{job_id}-{secrets.token_hex(4)}"
    d.mkdir(mode=0o700)
    return d


# --- reading a few files (proposal cards, the test command suggestion) --------------------------------------
MAX_LIST = 500
MAX_READ_FILES = 40
MAX_FILE_BYTES = 256 * 1024
MAX_READ_BYTES = 1024 * 1024


def read_files(root: Path, listed: list[str], patterns: list[str], read: list[str]) -> dict:
    """Paths among `listed` matching `patterns`, and the text of those matching `read` (capped; text only;
    never through a symlink or out of `root`)."""
    paths = matching(listed, patterns)
    files, total = [], 0
    root_real = os.path.realpath(root)
    for p in matching(paths, read)[:MAX_READ_FILES]:
        full = os.path.join(root_real, p)
        try:
            st = os.lstat(full)
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode) or not os.path.realpath(full).startswith(root_real + "/"):
            continue
        with open(full, "rb") as f:
            data = f.read(MAX_FILE_BYTES + 1)
        if b"\0" in data[:8192]:
            continue
        truncated = len(data) > MAX_FILE_BYTES
        text = data[:MAX_FILE_BYTES].decode("utf-8", errors="replace")
        total += len(text)
        if total > MAX_READ_BYTES:
            break
        files.append({"path": p, "text": text, "truncated": truncated, "mtime": int(st.st_mtime)})
    return {"paths": paths[:MAX_LIST], "more": len(paths) > MAX_LIST, "files": files}
