#!/usr/bin/env python3
"""hostprobe's agent launcher (M4.5a-3, ADR 0022). Stdlib only, like hostprobe; Linux only.

    sandbox.py run --worktree DIR [--sandbox litellm-only|no-network|files-only|off] [--port N] [--key-file F]
                   [--tool PACK]... [--lock-dir DIR]... [--dep SRC:NAME]... [--scratch DIR]
                   [--dep-mode overlay|ro] -- COMMAND ARGS...
    sandbox.py self-test            # one JSON line: {"available": bool, "reason": ..., "checks": {...}}

Every `opencode-local` run starts here (Paperclip's `process` runner execs this argv). Always:

- `--tool PACK`: a binary pack (ripgrep) is re-hashed against its install record, then its folder goes first
  on PATH. A pack that changed on disk stops the run.
- `--lock-dir DIR` (inside the worktree): created and made read-only, so OpenCode can't install its npm
  plugin there (`Npm.install` returns early on a folder it can't write; docs/m45a3.md).

With `--sandbox litellm-only`, the command also runs inside its own namespaces:

- **network**: an empty network namespace. LiteLLM is the only thing reachable: a relay inside listens on
  127.0.0.1:N and [::1]:N (the address the agent's config already uses) and forwards over a unix socket to
  this launcher, outside, which connects to LiteLLM on the host's loopback (port from deploy/.env). The relay
  is not a blind pipe: it passes only model calls (POST /v1/chat/completions, GET /v1/models), drops every
  credential header the request carries and signs it with **this run's key**, which LiteLLM limits to the
  local alias. So a key the agent finds on disk (the master key in deploy/.env, another run's key) is useless
  through it. No DNS: /etc/resolv.conf is empty and nothing routes.
- **files**: a fresh read-only copy of / (a new mount has no writers, so `ro` can't be refused); /run,
  /var/run, /tmp, /var/tmp, /mnt/wsl, /mnt/wslg, every /mnt/<drive> (WSL's Windows drives) and Switchboard's
  relay-socket folder are covered with empty tmpfs; every other listening unix socket (from /proc/net/unix)
  is covered with /dev/null; /dev is minimal (null, zero, full, random, urandom, tty, its own pty
  instance); the worktree is the one writable place besides a private /tmp. `pivot_root`, not chroot: the
  kernel refuses a nested user namespace from a chrooted process.
- **processes**: its own PID namespace with a fresh /proc, so it can't see or signal your other processes; the
  command runs as your uid again (a nested user namespace) with every capability dropped and no_new_privs set.

M4.5b (ADR 0024), Switchboard's own test runs, in a throwaway copy of the job's worktree:

- `--sandbox no-network`: the same namespaces and filesystem view, with no relay and no key: nothing at all is
  reachable but the namespace's own loopback. `--sandbox files-only` (a project that opted its tests into the
  network) keeps the host's network and DNS but everything else above.
- `--dep SRC:NAME`: the main checkout's dependency folder SRC (node_modules, .venv) appears at NAME inside the
  worktree as an overlay: the original is the read-only lower layer and writes (caches, test results) go to a
  throwaway upper layer under `--scratch`. If overlayfs can't be mounted (or `--dep-mode ro`), the folder is a
  read-only bind instead, and the log says so (`dependency folder NAME: read-only`).

If the sandbox was asked for and can't be set up, nothing runs (exit 125, with the reason). Never unsandboxed
by surprise: whether a run is sandboxed is decided before it starts, from `self-test` (hostprobe's /hw).
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import pwd
import re
import secrets
import signal
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE.parents[1] / "deploy" / ".env"
try:  # the account's home, never $HOME: Paperclip starts this with the agent's HOME (the worktree's)
    ACCOUNT_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)
except KeyError:  # no passwd entry (some containers)
    ACCOUNT_HOME = Path.home()
SOCK_DIR = ACCOUNT_HOME / ".switchboard" / "sandbox"
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
KEY_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,200}")
EXIT_SETUP = 125  # the sandbox (or a tool) couldn't be set up; nothing ran

CLONE_NEWNS, CLONE_NEWUSER, CLONE_NEWPID, CLONE_NEWNET = 0x00020000, 0x10000000, 0x20000000, 0x40000000
MS_RDONLY, MS_NOSUID, MS_NODEV, MS_NOEXEC = 1, 2, 4, 8
MS_BIND, MS_REC, MS_PRIVATE = 4096, 16384, 1 << 18
MNT_DETACH, AT_FDCWD, AT_RECURSIVE, MOUNT_ATTR_RDONLY = 2, -100, 0x8000, 1
PR_SET_PDEATHSIG, PR_CAPBSET_DROP, PR_SET_NO_NEW_PRIVS, PR_CAP_AMBIENT = 1, 24, 38, 47
SYS_PIVOT_ROOT = {"x86_64": 155, "aarch64": 41}
SYS_MOUNT_SETATTR = 442  # the same number on every architecture (the unified syscall table)

# The relay's allowlist: what an OpenAI-compatible client needs to call a model, and nothing else (no LiteLLM
# admin routes, no other API). Exact paths, no query strings.
ALLOWED = {
    ("POST", "/v1/chat/completions"),
    ("POST", "/chat/completions"),
    ("GET", "/v1/models"),
    ("GET", "/models"),
}
# Headers never forwarded: every way LiteLLM (or anything) might read a credential, LiteLLM's own control
# headers, and protocol switches. The run's key is added by the relay.
DROP_HEADER = re.compile(
    r"(?:authorization|proxy-authorization|cookie|api-key|upgrade|x-litellm-.*|.*(?:key|token|auth|secret).*)"
)
MAX_HEAD = 64 * 1024
COVERS = ("run", "var/run", "tmp", "var/tmp", "mnt/wsl", "mnt/wslg")
MODES = ("litellm-only", "no-network", "files-only", "off")
DEP_NAME_RE = re.compile(r"(?!\.\.?\Z)[A-Za-z0-9_.][A-Za-z0-9._-]{0,63}")
OVERLAY_UNSAFE = re.compile(r"[,:\\\s]")  # overlayfs option separators: such a path can't be a layer
DEVICES = ("null", "zero", "full", "random", "urandom", "tty")

_libc = None


def libc() -> ctypes.CDLL:
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
    return _libc


class SetupError(Exception):
    pass


def say(msg: str) -> None:
    """One line for the run log (Paperclip records the agent's stderr)."""
    try:
        os.write(2, f"switchboard-sandbox: {msg}\n".encode())
    except OSError:
        pass


def _check(rc: int, what: str) -> None:
    if rc != 0:
        e = ctypes.get_errno()
        raise SetupError(f"{what}: {os.strerror(e)}")


def mount(src: str | None, target: str, fstype: str | None, flags: int, data: str | None = None) -> None:
    rc = libc().mount(
        src.encode() if src else None,
        target.encode(),
        fstype.encode() if fstype else None,
        ctypes.c_ulong(flags),
        data.encode() if data else None,
    )
    _check(rc, f"mount {fstype or src or ''} on {target}")


def set_readonly(target: str, recursive: bool) -> None:
    attr = struct.pack("QQQQ", MOUNT_ATTR_RDONLY, 0, 0, 0)
    buf = ctypes.create_string_buffer(attr, len(attr))
    rc = libc().syscall(
        SYS_MOUNT_SETATTR,
        ctypes.c_int(AT_FDCWD),
        target.encode(),
        ctypes.c_uint(AT_RECURSIVE if recursive else 0),
        buf,
        ctypes.c_size_t(len(attr)),
    )
    _check(rc, f"read-only {target}")


def prctl(option: int, arg: int, arg2: int = 0) -> int:
    return libc().prctl(
        option, ctypes.c_ulong(arg), ctypes.c_ulong(arg2), ctypes.c_ulong(0), ctypes.c_ulong(0)
    )


def die_with_parent(parent: int) -> None:
    prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
    if os.getppid() != parent:  # the parent is already gone
        os._exit(EXIT_SETUP)


def write(path: str, text: str) -> None:
    with open(path, "w") as f:
        f.write(text)


# --- tools and locked folders (always) --------------------------------------------------------------------
def tool_bins(ids: list[str]) -> list[str]:
    """Each tool pack re-hashed against its install record; its bin folder. Raises SetupError."""
    if not ids:
        return []
    sys.path.insert(0, str(HERE))
    import packs  # noqa: PLC0415 - hostprobe's pack store, next to this file

    out = []
    for pid in ids:
        if not ID_RE.fullmatch(pid):
            raise SetupError(f"invalid tool id {pid!r}")
        v = packs.verify(pid)
        if not v["ok"]:
            raise SetupError(v["problem"] or f"{pid} failed its check")
        out.append(v["bin"])
    return out


def lock_dirs(dirs: list[str], worktree: str) -> None:
    """Create each folder (inside the worktree) and make it read-only."""
    for d in dirs:
        p = os.path.realpath(d)
        if not (p + "/").startswith(worktree + "/") or p == worktree:
            raise SetupError(f"{d} is not inside the worktree")
        os.makedirs(p, mode=0o755, exist_ok=True)
        os.chmod(p, 0o500)


# --- the relay --------------------------------------------------------------------------------------------
class Refused(Exception):
    pass


class Reader:
    def __init__(self, s: socket.socket):
        self.s, self.buf = s, b""

    def _more(self) -> bool:
        b = self.s.recv(65536)
        self.buf += b
        return bool(b)

    def until(self, sep: bytes, limit: int) -> bytes | None:
        while sep not in self.buf:
            if len(self.buf) > limit:
                raise Refused("request headers too large")
            if not self._more():
                if self.buf:
                    raise Refused("connection closed mid-request")
                return None
        i = self.buf.index(sep) + len(sep)
        out, self.buf = self.buf[:i], self.buf[i:]
        return out

    def copy(self, n: int, dst: socket.socket) -> None:
        while n > 0:
            if not self.buf and not self._more():
                raise Refused("connection closed mid-body")
            take, self.buf = self.buf[:n], self.buf[n:]
            dst.sendall(take)
            n -= len(take)


def refuse_reply(c: socket.socket, code: int, why: str) -> None:
    body = json.dumps({"error": {"message": f"Switchboard sandbox: {why}", "type": "sandbox"}}).encode()
    reason = {400: "Bad Request", 403: "Forbidden", 411: "Length Required"}.get(code, "Error")
    head = (
        f"HTTP/1.1 {code} {reason}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    )
    try:
        c.sendall(head.encode() + body)
    except OSError:
        pass


def forward_requests(c: socket.socket, u: socket.socket, key: str, stats: dict) -> None:
    """Client -> LiteLLM, one HTTP/1.1 request at a time: allowlisted method and path, credentials replaced
    with the run's key, the body framed exactly (Content-Length or chunked; anything else refused)."""
    r = Reader(c)
    try:
        while True:
            head = r.until(b"\r\n\r\n", MAX_HEAD)
            if head is None:
                return
            lines = head[:-4].decode("latin-1").split("\r\n")
            parts = lines[0].split(" ")
            if len(parts) != 3 or parts[2] not in ("HTTP/1.1", "HTTP/1.0"):
                raise Refused("not an HTTP request")
            method, target, version = parts
            if (method, target) not in ALLOWED:
                stats["refused"] += 1
                say(f"refused {method} {target[:80]} (only model calls pass)")
                refuse_reply(c, 403, f"{method} {target[:80]} is not allowed; only model calls pass")
                return
            keep, length, chunked = [], None, False
            for line in lines[1:]:
                name, sep, value = line.partition(":")
                if not sep or not name or name != name.strip() or not re.fullmatch(r"[!-~]+", name):
                    raise Refused("malformed header")
                n, v = name.lower(), value.strip()
                if n == "content-length":
                    if length is not None or not v.isdigit():
                        raise Refused("bad Content-Length")
                    length = int(v)
                elif n == "transfer-encoding":
                    if v.lower() != "chunked":
                        raise Refused("unsupported Transfer-Encoding")
                    chunked = True
                elif n == "host" or not DROP_HEADER.fullmatch(n):
                    keep.append(f"{name}: {v}")
            if chunked and length is not None:
                raise Refused("both Content-Length and chunked")
            if method == "POST" and length is None and not chunked:
                stats["refused"] += 1
                refuse_reply(c, 411, "a body needs Content-Length")
                return
            if length is not None:
                keep.append(f"Content-Length: {length}")
            if chunked:
                keep.append("Transfer-Encoding: chunked")
            out = f"{method} {target} {version}\r\n" + "".join(f"{h}\r\n" for h in keep)
            out += f"Authorization: Bearer {key}\r\n\r\n"
            u.sendall(out.encode("latin-1"))
            stats["requests"] += 1
            if length:
                r.copy(length, u)
            elif chunked:
                while True:
                    line = r.until(b"\r\n", 1024)
                    if line is None:
                        raise Refused("connection closed mid-body")
                    try:
                        size = int(line.split(b";")[0].strip(), 16)
                    except ValueError:
                        raise Refused("bad chunk size") from None
                    u.sendall(line)
                    if size == 0:
                        while True:  # trailers, then the blank line
                            t = r.until(b"\r\n", 8192)
                            if t is None:
                                raise Refused("connection closed mid-body")
                            u.sendall(t)
                            if t == b"\r\n":
                                break
                        break
                    r.copy(size + 2, u)
    except Refused as e:
        stats["refused"] += 1
        say(f"refused a request ({e})")
        refuse_reply(c, 400, str(e))
    except OSError:
        pass
    finally:
        for s in (u, c):
            try:
                s.shutdown(socket.SHUT_WR if s is u else socket.SHUT_RD)
            except OSError:
                pass


def pump(src: socket.socket, dst: socket.socket) -> None:
    """Raw bytes one way; the half-close is forwarded so a streamed (SSE) response ends."""
    try:
        while True:
            b = src.recv(65536)
            if not b:
                break
            dst.sendall(b)
    except OSError:
        pass
    try:
        dst.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def connect(target, family: int, deadline: float = 10.0) -> socket.socket:
    """Connect with a deadline, then block forever: a model may take minutes before its first byte (the
    M4.5a-2 bug was a connect timeout left on the socket, which also timed out reads)."""
    s = socket.socket(family, socket.SOCK_STREAM)
    s.settimeout(deadline)
    try:
        s.connect(target)
    except OSError:
        s.close()
        raise
    s.settimeout(None)
    return s


def host_side(srv: socket.socket, upstream: tuple[str, int], key: str, stats: dict) -> None:
    """Outside the sandbox: each connection from the relay socket -> LiteLLM, through the request filter."""

    def one(c: socket.socket) -> None:
        try:
            u = connect(upstream, socket.AF_INET)
        except OSError as e:
            say(f"LiteLLM at {upstream[0]}:{upstream[1]} isn't answering ({e.__class__.__name__})")
            refuse_reply(c, 502 if False else 400, "LiteLLM isn't answering")
            c.close()
            return
        t = threading.Thread(target=pump, args=(u, c), daemon=True)
        t.start()
        forward_requests(c, u, key, stats)
        t.join()
        c.close()
        u.close()

    while True:
        try:
            c, _ = srv.accept()
        except OSError:
            return
        threading.Thread(target=one, args=(c,), daemon=True).start()


def inner_relay(listeners: list[socket.socket], sock_path: str) -> None:
    """Inside: 127.0.0.1:N and [::1]:N -> the unix socket. Bytes only; the filtering is outside."""

    def one(c: socket.socket) -> None:
        try:
            u = connect(sock_path, socket.AF_UNIX)
        except OSError:
            c.close()
            return
        t = threading.Thread(target=pump, args=(u, c), daemon=True)
        t.start()
        pump(c, u)
        t.join()
        c.close()
        u.close()

    def accept(s: socket.socket) -> None:
        while True:
            try:
                c, _ = s.accept()
            except OSError:
                return
            threading.Thread(target=one, args=(c,), daemon=True).start()

    for s in listeners:
        threading.Thread(target=accept, args=(s,), daemon=True).start()


# --- namespaces -------------------------------------------------------------------------------------------
def lo_up() -> None:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        import fcntl  # noqa: PLC0415

        ifr = struct.pack("16sH14x", b"lo", 0)
        flags = struct.unpack("16sH14x", fcntl.ioctl(s, 0x8913, ifr))[1]  # SIOCGIFFLAGS
        fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", flags | 1))  # SIOCSIFFLAGS, IFF_UP
    finally:
        s.close()


def drop_caps() -> None:
    last = int(Path("/proc/sys/kernel/cap_last_cap").read_text())
    for c in range(last + 1):  # the bounding set first: it needs CAP_SETPCAP, which capset() removes
        if prctl(PR_CAPBSET_DROP, c) != 0:
            raise SetupError("dropping the capability bounding set failed")
    prctl(PR_CAP_AMBIENT, 4)  # PR_CAP_AMBIENT_CLEAR_ALL
    if prctl(PR_SET_NO_NEW_PRIVS, 1) != 0:
        raise SetupError("no_new_privs failed")
    hdr = struct.pack("Ii", 0x20080522, 0)  # _LINUX_CAPABILITY_VERSION_3
    data = ctypes.create_string_buffer(24)  # two zeroed {effective, permitted, inheritable}
    _check(libc().capset(ctypes.c_char_p(hdr), data), "capset")


def map_ids(inside_uid: int, outside_uid: int, inside_gid: int, outside_gid: int) -> None:
    write("/proc/self/setgroups", "deny")
    write("/proc/self/uid_map", f"{inside_uid} {outside_uid} 1")
    write("/proc/self/gid_map", f"{inside_gid} {outside_gid} 1")


def unix_socket_paths() -> list[str]:
    """Every unix socket bound to a path on this machine (read in the host's network namespace)."""
    out = []
    try:
        with open("/proc/net/unix") as f:
            next(f, None)
            for line in f:
                parts = line.split(None, 7)
                if len(parts) == 8 and parts[7].startswith("/"):
                    out.append(parts[7].rstrip("\n"))
    except OSError:
        pass
    return sorted(set(out))


def mount_deps(
    nr: str, worktree: str, deps: list[tuple[str, str]], scratch: str | None, mode: str
) -> list[str]:
    """Each dependency folder at NAME inside the worktree: an overlay over the original (writes go to a
    throwaway upper layer), or a read-only bind when overlayfs can't be used. Returns one word per folder."""
    out = []
    for i, (src, name) in enumerate(deps):
        target = nr + worktree + "/" + name
        how = "read-only"
        if mode == "overlay" and scratch and not OVERLAY_UNSAFE.search(src + scratch):
            upper, work = f"{scratch}/{i}/upper", f"{scratch}/{i}/work"
            os.makedirs(upper, exist_ok=True)
            os.makedirs(work, exist_ok=True)
            try:
                mount(
                    "overlay",
                    target,
                    "overlay",
                    MS_NOSUID | MS_NODEV,
                    f"lowerdir={src},upperdir={upper},workdir={work}",
                )
                how = "overlay"
            except SetupError:
                how = "read-only"
        if how == "read-only":
            mount(src, target, None, MS_BIND | MS_REC)
            set_readonly(target, recursive=True)
        out.append(how)
    return out


def confine_files(
    worktree: str,
    relay_sock: str | None,
    sockets: list[str],
    deps: list[tuple[str, str]] | None = None,
    scratch: str | None = None,
    dep_mode: str = "overlay",
    keep_dns: bool = False,
) -> list[str]:
    """The filesystem view (see the module docstring). Runs as root of the outer user namespace."""
    mount(None, "/", None, MS_REC | MS_PRIVATE)
    mount("tmpfs", "/run", "tmpfs", MS_NOSUID | MS_NODEV, "mode=700")  # scratch space for the new root
    nr = "/run/sbxroot"
    os.mkdir(nr)
    mount("/", nr, None, MS_BIND | MS_REC)
    set_readonly(nr, recursive=True)
    for d in COVERS:
        p = os.path.join(nr, d)
        if os.path.isdir(p) and not os.path.islink(p):
            mount("tmpfs", p, "tmpfs", MS_NOSUID | MS_NODEV, "mode=1777")
    mnt = os.path.join(nr, "mnt")
    if os.path.isdir(mnt):
        for e in sorted(os.listdir(mnt)):
            p = os.path.join(mnt, e)
            if re.fullmatch(r"[a-z]", e) and os.path.isdir(p) and not os.path.islink(p):
                mount("tmpfs", p, "tmpfs", MS_RDONLY | MS_NOSUID | MS_NODEV, "mode=755")
    # Processes: a fresh /proc for this PID namespace.
    mount("proc", nr + "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC)
    # Devices: a minimal /dev, with its own pty instance (your terminals aren't in it).
    dev = nr + "/dev"
    mount("tmpfs", dev, "tmpfs", MS_NOSUID, "mode=755")
    for name in DEVICES:
        if os.path.exists("/dev/" + name):
            open(f"{dev}/{name}", "w").close()
            mount("/dev/" + name, f"{dev}/{name}", None, MS_BIND)
    for d in ("pts", "shm"):
        os.mkdir(f"{dev}/{d}")
    mount("devpts", dev + "/pts", "devpts", MS_NOSUID | MS_NOEXEC, "newinstance,ptmxmode=0666,mode=620")
    mount("tmpfs", dev + "/shm", "tmpfs", MS_NOSUID | MS_NODEV, "mode=1777")
    for link, to in (
        ("ptmx", "pts/ptmx"),
        ("fd", "/proc/self/fd"),
        ("stdin", "/proc/self/fd/0"),
        ("stdout", "/proc/self/fd/1"),
        ("stderr", "/proc/self/fd/2"),
    ):
        os.symlink(to, f"{dev}/{link}")
    # This run's relay socket at a private path; the folder holding every run's socket is hidden.
    if relay_sock:
        open(nr + "/run/sbx-relay.sock", "w").close()
        mount(relay_sock, nr + "/run/sbx-relay.sock", None, MS_BIND)
    sdir = nr + str(SOCK_DIR)
    if os.path.isdir(sdir):
        mount("tmpfs", sdir, "tmpfs", MS_RDONLY | MS_NOSUID | MS_NODEV, "mode=755")
    # The worktree, from the original (writable) tree.
    target = nr + worktree
    if not os.path.isdir(target):
        os.makedirs(target)  # under a tmpfs cover (a worktree in /tmp)
    mount(worktree, target, None, MS_BIND | MS_REC)
    dep_how = mount_deps(nr, worktree, deps or [], scratch, dep_mode)
    # Switch root. pivot_root, not chroot (see the docstring); then the old root is detached entirely.
    pr = SYS_PIVOT_ROOT[platform.machine()]
    os.chdir(nr)
    _check(libc().syscall(pr, b".", b"."), "pivot_root")
    _check(libc().umount2(b".", MNT_DETACH), "detaching the old root")
    os.chdir("/")
    # No DNS (after the switch, so a symlinked resolv.conf resolves inside the new root).
    if not keep_dns and os.path.isfile("/etc/resolv.conf"):
        try:
            mount("/dev/null", "/etc/resolv.conf", None, MS_BIND)
        except SetupError:
            pass  # a dangling symlink into the covered /run: already nothing to read
    # Every other listening unix socket (docker.sock under your home, an IDE's, a tmux server's): covered.
    for p in sockets:
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if stat.S_ISSOCK(st.st_mode) and p != "/run/sbx-relay.sock":
            try:
                mount("/dev/null", p, None, MS_BIND)
            except SetupError:
                pass
    set_readonly("/dev", recursive=False)
    return dep_how


class Opts:
    def __init__(self) -> None:
        self.worktree = ""
        self.sandbox = "off"
        self.port = 4000
        self.key_file: str | None = None
        self.tools: list[str] = []
        self.lock: list[str] = []
        self.cmd: list[str] = []
        self.upstream: tuple[str, int] | None = None  # self-test only
        self.quiet = False
        self.deps: list[tuple[str, str]] = []
        self.scratch: str | None = None
        self.dep_mode = "overlay"


def parse(argv: list[str]) -> Opts:
    o = Opts()
    if "--" not in argv:
        raise SetupError("usage: sandbox.py run --worktree DIR [options] -- COMMAND ...")
    i = argv.index("--")
    opts, o.cmd = argv[:i], argv[i + 1 :]
    if not o.cmd:
        raise SetupError("no command")
    it = iter(opts)
    for a in it:
        if a in (
            "--worktree",
            "--sandbox",
            "--port",
            "--key-file",
            "--tool",
            "--lock-dir",
            "--dep",
            "--scratch",
            "--dep-mode",
        ):
            v = next(it, None)
            if v is None:
                raise SetupError(f"{a} needs a value")
            if a == "--worktree":
                o.worktree = v
            elif a == "--sandbox":
                if v not in MODES:
                    raise SetupError("--sandbox: " + ", ".join(MODES))
                o.sandbox = v
            elif a == "--port":
                if not v.isdigit() or not 0 < int(v) < 65536:
                    raise SetupError("--port: a TCP port")
                o.port = int(v)
            elif a == "--key-file":
                o.key_file = v
            elif a == "--tool":
                o.tools.append(v)
            elif a == "--dep":
                src, sep, name = v.rpartition(":")
                if (
                    not sep
                    or not os.path.isabs(src)
                    or not os.path.isdir(src)
                    or not DEP_NAME_RE.fullmatch(name)
                    or name in (".", "..")
                ):
                    raise SetupError("--dep: SRC:NAME, an existing absolute folder and a plain folder name")
                o.deps.append((os.path.realpath(src), name))
            elif a == "--scratch":
                if not os.path.isabs(v) or not os.path.isdir(v):
                    raise SetupError("--scratch: an existing absolute folder")
                o.scratch = os.path.realpath(v)
            elif a == "--dep-mode":
                if v not in ("overlay", "ro"):
                    raise SetupError("--dep-mode: overlay or ro")
                o.dep_mode = v
            else:
                o.lock.append(v)
        else:
            raise SetupError(f"unknown option {a}")
    if not o.worktree or not os.path.isabs(o.worktree) or not os.path.isdir(o.worktree):
        raise SetupError("--worktree: an existing absolute folder")
    o.worktree = os.path.realpath(o.worktree)
    for src, name in o.deps:
        t = os.path.join(o.worktree, name)
        if os.path.islink(t) or not os.path.isdir(t):
            raise SetupError(f"--dep: {name} must be an empty folder in the worktree (its mount point)")
        if o.worktree == src or (src + "/").startswith(o.worktree + "/"):
            raise SetupError("--dep: the dependency folder can't be inside the worktree")
    if o.deps and o.sandbox in ("off", "litellm-only"):
        raise SetupError("--dep needs --sandbox no-network or files-only")
    if o.scratch and (o.scratch == o.worktree or (o.scratch + "/").startswith(o.worktree + "/")):
        raise SetupError("--scratch can't be inside the worktree")
    return o


def litellm_port() -> int:
    """LiteLLM's port on the host's loopback, from deploy/.env (the router never supplies it)."""
    try:
        for line in ENV_FILE.read_text().splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() == "LITELLM_PORT":
                v = v.strip().strip("'\"")
                if v.isdigit() and 0 < int(v) < 65536:
                    return int(v)
    except OSError:
        pass
    return 4000


def read_key(path: str | None) -> str:
    if not path:
        raise SetupError("the sandbox needs the run's key file (--key-file)")
    try:
        key = Path(path).read_text().strip()
    except OSError as e:
        raise SetupError(f"can't read the run's key file ({e.__class__.__name__})") from None
    if not KEY_RE.fullmatch(key):
        raise SetupError("the run's key file doesn't hold a LiteLLM key")
    return key


def exit_code(status: int) -> int:
    code = os.waitstatus_to_exitcode(status)
    return code if code >= 0 else 128 - code


def forward_signals(pid_ref: list[int]) -> None:
    def fwd(sig, _frame):
        if pid_ref[0] > 0:
            try:
                os.kill(pid_ref[0], sig)
            except ProcessLookupError:
                pass

    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sg, fwd)


def sandboxed(o: Opts, env: dict[str, str]) -> int:
    """Launcher (host) -> S (new user/net/mount/pid namespaces) -> P1 (pid 1: mounts, relay) -> command."""
    if platform.system() != "Linux" or platform.machine() not in SYS_PIVOT_ROOT:
        raise SetupError(f"not supported on {platform.system()} {platform.machine()}")
    relay = o.sandbox == "litellm-only"
    key = read_key(o.key_file) if relay else ""
    upstream = o.upstream or ("127.0.0.1", litellm_port())
    uid, gid = os.getuid(), os.getgid()
    sock_path, srv = "", None
    if relay:
        SOCK_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(SOCK_DIR, 0o700)
        for old in SOCK_DIR.glob("*.sock"):  # a launcher that was SIGKILLed leaves its socket behind
            m = re.fullmatch(r"(\d+)-[0-9a-f]+\.sock", old.name)
            if m and not Path(f"/proc/{m.group(1)}").exists():
                old.unlink(missing_ok=True)
        sock_path = str(SOCK_DIR / f"{os.getpid()}-{secrets.token_hex(4)}.sock")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        old_umask = os.umask(0o177)
        try:
            srv.bind(sock_path)
        finally:
            os.umask(old_umask)
        srv.listen(64)
    sockets = unix_socket_paths()
    # Fork before any thread starts: CLONE_NEWUSER needs a single-threaded process.
    r, w = os.pipe()  # the reason, if setup fails inside
    me = os.getpid()
    pid = os.fork()
    if pid == 0:
        os.close(r)
        try:
            die_with_parent(me)
            if srv:
                srv.close()
            ns_child(o, env, uid, gid, sock_path, sockets, w)
        except BaseException as e:  # noqa: BLE001 - reported through the pipe, never a traceback
            try:
                os.write(w, str(e).encode()[:400] if isinstance(e, SetupError) else repr(e).encode()[:400])
            except OSError:
                pass
            os._exit(EXIT_SETUP)
        os._exit(EXIT_SETUP)
    os.close(w)
    stats = {"requests": 0, "refused": 0}
    if srv:
        threading.Thread(target=host_side, args=(srv, upstream, key, stats), daemon=True).start()
    ref = [pid]
    forward_signals(ref)
    _, status = os.waitpid(pid, 0)
    code = exit_code(status)
    why = b""
    try:
        why = os.read(r, 400)
    except OSError:
        pass
    os.close(r)
    if srv:
        srv.close()
        try:
            os.unlink(sock_path)
        except FileNotFoundError:
            pass
    if why:
        raise SetupError(why.decode(errors="replace"))
    if relay and not o.quiet:
        say(f"done: {stats['requests']} model call(s) relayed, {stats['refused']} refused")
    return code


def ns_child(o: Opts, env, uid: int, gid: int, sock_path: str, sockets: list[str], w: int) -> None:
    """S: new namespaces, mapped to root inside; P1 (pid 1 of the new PID namespace) does the rest."""
    net = CLONE_NEWNET if o.sandbox in ("litellm-only", "no-network") else 0
    _check(libc().unshare(CLONE_NEWUSER | net | CLONE_NEWNS | CLONE_NEWPID), "user namespaces")
    map_ids(0, uid, 0, gid)
    p1 = os.fork()
    if p1 == 0:
        die_with_parent(0)  # the parent is outside this PID namespace
        pid1(o, env, uid, gid, sock_path, sockets, w)
        os._exit(EXIT_SETUP)
    os.close(w)
    ref = [p1]
    forward_signals(ref)
    _, status = os.waitpid(p1, 0)
    os._exit(exit_code(status))


def pid1(o: Opts, env, uid: int, gid: int, sock_path: str, sockets: list[str], w: int) -> None:
    relay = o.sandbox == "litellm-only"
    if o.sandbox != "files-only":
        lo_up()
    dep_how = confine_files(
        o.worktree,
        sock_path if relay else None,
        sockets,
        o.deps,
        o.scratch,
        o.dep_mode,
        keep_dns=o.sandbox == "files-only",
    )
    listeners = []
    for fam, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")) if relay else ():
        try:
            s = socket.socket(fam, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, o.port))
            s.listen(64)
            listeners.append(s)
        except OSError:
            if fam == socket.AF_INET:
                raise SetupError(f"the relay couldn't listen on 127.0.0.1:{o.port}") from None
    if not o.quiet:
        if relay:
            say(
                "sandboxed: only LiteLLM is reachable (model calls, signed with this run's key); "
                "files outside the worktree are read-only; no DNS, no host sockets, no other processes"
            )
        elif o.sandbox == "no-network":
            say(
                "sandboxed: no network at all; files outside the worktree are read-only; no host sockets, "
                "no other processes"
            )
        else:
            say(
                "sandboxed: network allowed (the project opted in); files outside the worktree are "
                "read-only; no host sockets, no other processes"
            )
        for (_, name), how in zip(o.deps, dep_how, strict=True):
            say(f"dependency folder {name}: {how}")
    # Fork the command before any relay thread starts (the nested user namespace needs one thread).
    a = os.fork()
    if a == 0:
        try:
            for s in listeners:
                s.close()
            die_with_parent(1)
            _check(libc().unshare(CLONE_NEWUSER), "nested user namespace")
            map_ids(uid, 0, gid, 0)
            drop_caps()
            os.chdir(o.worktree)
            os.close(w)
            os.execvpe(o.cmd[0], o.cmd, env)  # noqa: S606 - the run's own argv, from the router
        except BaseException as e:  # noqa: BLE001
            try:
                os.write(
                    w,
                    (str(e) if isinstance(e, SetupError) else f"couldn't start {o.cmd[0]}: {e}").encode()[
                        :400
                    ],
                )
            except OSError:
                pass
            os._exit(EXIT_SETUP if isinstance(e, SetupError) else 127)
    os.close(w)
    if relay:
        inner_relay(listeners, "/run/sbx-relay.sock")
    ref = [a]
    forward_signals(ref)
    code = EXIT_SETUP
    while True:  # pid 1 reaps every orphan; the run ends when the command does
        try:
            pid, status = os.waitpid(-1, 0)
        except ChildProcessError:
            break
        if pid == a:
            code = exit_code(status)
            break
    os._exit(code)  # pid 1 exiting kills everything left in the namespace


def run(argv: list[str], upstream: tuple[str, int] | None = None, quiet: bool = False) -> int:
    try:
        o = parse(argv)
        o.upstream, o.quiet = upstream, quiet
        env = dict(os.environ)
        bins = tool_bins(o.tools)
        if bins:
            env["PATH"] = ":".join([*bins, env.get("PATH") or "/usr/bin:/bin"])
        lock_dirs(o.lock, o.worktree)
        if o.sandbox == "off":
            os.chdir(o.worktree)
            os.execvpe(o.cmd[0], o.cmd, env)  # noqa: S606 - the run's own argv, from the router
        return sandboxed(o, env)
    except SetupError as e:
        say(f"couldn't start the run: {e}")
        return EXIT_SETUP
    except OSError as e:
        say(f"couldn't start the run: {e}")
        return 127


# --- self-test --------------------------------------------------------------------------------------------
CHECK = r"""
import json, os, socket, sys
out = {}
out["uid"] = os.getuid() == int(sys.argv[1])
st = open("/proc/self/status").read()
out["capeff_zero"] = "CapEff:\t0000000000000000" in st and "CapBnd:\t0000000000000000" in st
def blocked(fn):
    try:
        fn(); return False
    except OSError:
        return True
out["no_public_ip"] = blocked(lambda: socket.create_connection(("1.1.1.1", 443), 2).close())
out["no_dns"] = blocked(lambda: socket.getaddrinfo("example.com", 443))
out["root_read_only"] = blocked(lambda: open("/etc/.sbx-selftest", "w"))
out["sees_no_host_processes"] = sorted(int(p) for p in os.listdir("/proc") if p.isdigit())[0] == 1
open(".sbx-selftest", "w").write("x"); os.unlink(".sbx-selftest"); out["worktree_writable"] = True
s = socket.create_connection(("127.0.0.1", int(sys.argv[2])), 5)
s.sendall(b"GET /v1/models HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer sk-not-this-one\r\n\r\n")
out["relay"] = s.recv(4096).split(b" ")[1:2] == [b"200"]
s.close()
s = socket.create_connection(("127.0.0.1", int(sys.argv[2])), 5)
s.sendall(b"POST /key/generate HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\n\r\n{}")
out["admin_refused"] = s.recv(4096).split(b" ")[1:2] == [b"403"]
print(json.dumps(out))
"""


def self_test() -> dict:
    """The real mechanism end to end, against a stand-in for LiteLLM: {available, reason, checks}."""
    import http.server  # noqa: PLC0415

    seen: dict = {}

    class Stub(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            seen["auth"] = self.headers.get("Authorization")
            body = b'{"data": []}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    stub = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    key = "sk-selftest-" + secrets.token_hex(8)
    port = 4000
    with tempfile.TemporaryDirectory(prefix="sbx-selftest-") as td:
        kf = os.path.join(td, "key")
        Path(kf).write_text(key)
        wt = os.path.join(td, "wt")
        os.mkdir(wt)
        argv = [
            "--worktree",
            wt,
            "--sandbox",
            "litellm-only",
            "--port",
            str(port),
            "--key-file",
            kf,
            "--",
            sys.executable,
            "-I",
            "-c",
            CHECK,
            str(os.getuid()),
            str(port),
        ]
        try:
            p = subprocess.run(  # noqa: S603 - this file, fixed arguments
                [
                    sys.executable,
                    "-I",
                    str(Path(__file__).resolve()),
                    "_self-test-run",
                    str(stub.server_address[1]),
                    *argv,
                ],
                capture_output=True,
                text=True,
                timeout=30,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            code, out, err = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            code, out, err = None, "", "timed out"
    stub.shutdown()
    try:
        checks = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        checks = {}
    checks["key_injected"] = seen.get("auth") == f"Bearer {key}"
    failed = [k for k, v in checks.items() if not v]
    if code != 0 or not checks or failed:
        reason = (
            f"the check failed: {', '.join(failed)}"
            if checks and failed
            else _setup_reason(err)
            if code == EXIT_SETUP
            else f"the check exited {code}"
        )
        return {"available": False, "reason": reason, "checks": checks}
    return {"available": True, "reason": None, "checks": checks}


TEST_CHECK = r"""
import json, os, socket
out = {}
def blocked(fn):
    try:
        fn(); return False
    except OSError:
        return True
out["no_public_ip"] = blocked(lambda: socket.create_connection(("1.1.1.1", 443), 2).close())
out["root_read_only"] = blocked(lambda: open("/etc/.sbx-selftest", "w"))
open(".sbx-selftest", "w").write("x"); os.unlink(".sbx-selftest"); out["worktree_writable"] = True
out["dep_readable"] = open("deps/marker").read() == "orig"
out["dep_writable"] = not blocked(lambda: open("deps/cache.txt", "w").write("x"))
print(json.dumps(out))
"""


def test_mode_check() -> dict:
    """M4.5b: the mode Switchboard's own test runs use (no network, a dependency folder as an overlay).
    {available, overlay, reason}. `overlay` False means dependency folders are read-only binds instead."""
    with tempfile.TemporaryDirectory(prefix="sbx-testmode-") as td:
        wt, dep, scratch = (os.path.join(td, n) for n in ("wt", "dep", "scratch"))
        for d in (wt, dep, scratch, os.path.join(wt, "deps")):
            os.mkdir(d)
        Path(dep, "marker").write_text("orig")
        argv = [
            "--worktree",
            wt,
            "--sandbox",
            "no-network",
            "--dep",
            f"{dep}:deps",
            "--scratch",
            scratch,
            "--",
            sys.executable,
            "-I",
            "-c",
            TEST_CHECK,
        ]
        try:
            p = subprocess.run(  # noqa: S603 - this file, fixed arguments
                [sys.executable, "-I", str(Path(__file__).resolve()), "run", *argv],
                capture_output=True,
                text=True,
                timeout=30,
                stdin=subprocess.DEVNULL,
                check=False,
            )
            code, out, err = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            code, out, err = None, "", "timed out"
        untouched = sorted(os.listdir(dep)) == ["marker"]
    try:
        checks = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        checks = {}
    overlay = bool(checks.pop("dep_writable", False)) and untouched and "deps: overlay" in err
    failed = [k for k, v in checks.items() if not v]
    if code != 0 or not checks or failed or not untouched:
        reason = (
            f"the check failed: {', '.join(failed)}"
            if checks and failed
            else "a dependency folder was changed"
            if not untouched
            else _setup_reason(err)
            if code == EXIT_SETUP
            else f"the check exited {code}"
        )
        return {"available": False, "overlay": False, "reason": reason}
    return {"available": True, "overlay": overlay, "reason": None}


def _setup_reason(err: str) -> str:
    """The launcher's own words (\"couldn't start the run: user namespaces: Operation not permitted\")."""
    for line in reversed(err.strip().splitlines()):
        if "couldn't start the run:" in line:
            why = line.split("couldn't start the run:", 1)[1].strip()
            if why.startswith("user namespaces"):
                return f"user namespaces are off or restricted on this machine ({why})"
            return why[:200]
    return "the sandbox couldn't start"


def main(argv: list[str]) -> int:
    if argv[:1] == ["self-test"]:
        try:
            r = self_test()
        except Exception as e:  # noqa: BLE001 - reported, never a traceback
            r = {
                "available": False,
                "reason": f"the check couldn't run ({e.__class__.__name__})",
                "checks": {},
            }
        try:
            r["tests"] = test_mode_check()
        except Exception as e:  # noqa: BLE001
            r["tests"] = {
                "available": False,
                "overlay": False,
                "reason": f"the check couldn't run ({e.__class__.__name__})",
            }
        r["launcher"] = [sys.executable, "-I", str(Path(__file__).resolve())]
        print(json.dumps(r))
        return 0
    if argv[:1] == ["run"]:
        return run(argv[1:])
    if argv[:1] == ["_self-test-run"] and len(argv) > 1 and argv[1].isdigit():  # self_test's stand-in LiteLLM
        return run(argv[2:], upstream=("127.0.0.1", int(argv[1])), quiet=True)
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
