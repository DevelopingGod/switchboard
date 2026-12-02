"""The agent launcher (M4.5a-3, ADR 0022). Run: python3 -m unittest discover -s services/hostprobe/tests

Every test runs the real mechanism (user, network, mount and PID namespaces, the relay) against a stand-in for
LiteLLM on this machine's loopback, through the launcher's `_self-test-run` entry (the only way to point the
relay at another port). Skipped where user namespaces are off: that path has its own test (`self-test` says
so, and a run that asked for the sandbox doesn't run at all).
"""

import hashlib
import http.server
import json
import os
import pwd
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import packs  # noqa: E402
import sandbox  # noqa: E402

LAUNCHER = str(Path(sandbox.__file__).resolve())
AVAILABLE = sandbox.self_test()["available"] if sys.platform == "linux" else False


class Stub(http.server.BaseHTTPRequestHandler):
    """LiteLLM's stand-in: records what reached it; `/v1/chat/completions` can wait or stream."""

    protocol_version = "HTTP/1.1"
    seen: list[dict] = []
    delay = 0.0

    def do_GET(self):  # noqa: N802
        self._record(b"")
        self._reply(b'{"data": [{"id": "local-agent"}]}')

    def do_POST(self):  # noqa: N802
        if self.headers.get("Transfer-Encoding") == "chunked":
            body = b""
            while True:
                size = int(self.rfile.readline().split(b";")[0], 16)
                if size == 0:
                    self.rfile.readline()
                    break
                body += self.rfile.read(size)
                self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self._record(body)
        if b'"stream": true' in body:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            for i in range(3):
                self.wfile.write(f"data: {i}\n\n".encode())
                self.wfile.flush()
                time.sleep(0.3)
            self.wfile.write(b"data: [DONE]\n\n")
            self.close_connection = True
            return
        time.sleep(type(self).delay)
        self._reply(b'{"choices": [{"message": {"content": "ok"}}]}')

    def _record(self, body: bytes):
        type(self).seen.append({"path": self.path, "headers": dict(self.headers), "body": body})

    def _reply(self, body: bytes):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@unittest.skipUnless(AVAILABLE, "user namespaces are off here (the unavailable path is tested below)")
class SandboxTests(unittest.TestCase):
    def setUp(self):
        Stub.seen, Stub.delay = [], 0.0
        self.stub = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=self.stub.serve_forever, daemon=True).start()
        self.addCleanup(self.stub.server_close)
        self.addCleanup(self.stub.shutdown)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.base = base
        self.wt = base / "wt"
        self.wt.mkdir()
        self.key = "sk-thisrunskey-" + "a" * 16
        (base / "key").write_text(self.key)
        self.port = 4000

    def argv(self, code: str, *extra: str) -> list[str]:
        return [
            sys.executable, "-I", LAUNCHER, "_self-test-run", str(self.stub.server_address[1]),
            "--worktree", str(self.wt), "--sandbox", "litellm-only", "--port", str(self.port),
            "--key-file", str(self.base / "key"), *extra, "--", sys.executable, "-I", "-c", code,
        ]  # fmt: skip

    def run_in(self, code: str, *extra: str, timeout: float = 60) -> subprocess.CompletedProcess:
        return subprocess.run(
            self.argv(code, *extra), capture_output=True, text=True, timeout=timeout, check=False
        )

    def http(self, request: bytes) -> str:
        """Python, inside: send `request` to the relay, print the status line."""
        return (
            "import socket\n"
            f"s = socket.create_connection(('127.0.0.1', {self.port}), 30)\n"
            f"s.sendall({request!r})\n"
            "buf = b''\n"
            "while b'\\r\\n\\r\\n' not in buf:\n"
            "    b = s.recv(65536)\n"
            "    if not b: break\n"
            "    buf += b\n"
            "print(buf.split(b'\\r\\n')[0].decode())\n"
        )

    # --- the relay -----------------------------------------------------------------------------------------
    def test_a_model_call_passes_signed_with_this_runs_key_and_nothing_else(self):
        body = b'{"model": "local-agent"}'
        req = (
            b"POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
            b"Authorization: Bearer sk-master-key-found-on-disk\r\nx-api-key: sk-another\r\n"
            b"x-litellm-tags: cloud\r\nCookie: a=b\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\n\r\n"
            + body
        )
        r = self.run_in(self.http(req))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("200", r.stdout)
        seen = Stub.seen[-1]
        self.assertEqual(seen["body"], body)
        h = {k.lower(): v for k, v in seen["headers"].items()}
        self.assertEqual(h["authorization"], f"Bearer {self.key}")
        for gone in ("x-api-key", "x-litellm-tags", "cookie"):
            self.assertNotIn(gone, h)

    def test_anything_but_a_model_call_is_refused_before_litellm(self):
        for req in (
            b"POST /key/generate HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\n\r\n{}",
            b"GET /v1/models?api_key=x HTTP/1.1\r\nHost: x\r\n\r\n",
            b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n",
        ):
            r = self.run_in(self.http(req))
            self.assertIn("403", r.stdout, req)
        self.assertEqual(Stub.seen, [])

    def test_bad_framing_is_refused(self):
        r = self.run_in(
            self.http(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: gzip\r\n\r\n")
        )
        self.assertIn("400", r.stdout)
        r = self.run_in(self.http(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\n\r\n"))
        self.assertIn("411", r.stdout)
        self.assertEqual(Stub.seen, [])

    def test_a_chunked_body_and_keep_alive_both_reach_litellm(self):
        req = (
            b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
            b'5\r\n{"a":\r\n3\r\n 1}\r\n0\r\n\r\n'
        )
        code = (
            "import socket\n"
            f"s = socket.create_connection(('127.0.0.1', {self.port}), 30)\n"
            "f = s.makefile('rb')\n"
            "for _ in range(2):\n"
            f"    s.sendall({req!r})\n"
            "    status = f.readline(); n = 0\n"
            "    while (line := f.readline()) != b'\\r\\n':\n"
            "        if line.lower().startswith(b'content-length'): n = int(line.split(b':')[1])\n"
            "    f.read(n); print(status.decode().strip())\n"
        )
        r = self.run_in(code)
        self.assertEqual(r.stdout.split("\n")[:2], ["HTTP/1.1 200 OK", "HTTP/1.1 200 OK"], r.stderr)
        self.assertEqual([s["body"] for s in Stub.seen], [b'{"a": 1}', b'{"a": 1}'])

    def test_a_slow_first_byte_is_not_cut_off(self):
        """The M4.5a-2 bug: a connect timeout left on the socket also timed out reads."""
        Stub.delay = 12  # longer than the relay's 10 s connect deadline
        body = b'{"model": "m"}'
        req = b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: 14\r\n\r\n" + body
        r = self.run_in(self.http(req), timeout=90)
        self.assertIn("200", r.stdout, r.stderr)

    def test_a_streamed_reply_arrives_in_pieces_and_ends(self):
        body = b'{"stream": true}'
        req = b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nContent-Length: 16\r\n\r\n" + body
        code = (
            "import socket, time\n"
            f"s = socket.create_connection(('127.0.0.1', {self.port}), 30)\n"
            f"s.sendall({req!r})\n"
            "t0 = time.monotonic(); times = []; data = b''\n"
            "while True:\n"
            "    b = s.recv(65536)\n"
            "    if not b: break\n"
            "    data += b; times.append(round(time.monotonic() - t0, 2))\n"
            "print(len(times), data.count(b'data:'), b'[DONE]' in data)\n"
        )
        r = self.run_in(code, timeout=60)
        n, events, done = r.stdout.split()
        self.assertGreaterEqual(int(n), 3, r.stdout)  # arrived incrementally, not buffered to the end
        self.assertEqual((events, done), ("4", "True"))

    # --- what the command can't reach ----------------------------------------------------------------------
    def test_nothing_else_is_reachable(self):
        other = socket.socket()
        other.bind(("127.0.0.1", 0))
        other.listen(1)
        self.addCleanup(other.close)
        code = (
            "import socket, time, json\n"
            "out = {}\n"
            "def t(name, fn):\n"
            "    t0 = time.monotonic()\n"
            "    try: fn(); out[name] = 'reached'\n"
            "    except OSError as e: out[name] = round(time.monotonic() - t0, 2)\n"
            "t('public', lambda: socket.create_connection(('1.1.1.1', 443), 5))\n"
            "t('dns', lambda: socket.getaddrinfo('registry.npmjs.org', 443))\n"
            f"t('host_port', lambda: socket.create_connection(('127.0.0.1', {other.getsockname()[1]}), 5))\n"
            f"lp = {self.stub.server_address[1]}\n"
            "t('litellm', lambda: socket.create_connection(('127.0.0.1', lp), 2))\n"
            "print(json.dumps(out))\n"
        )
        r = self.run_in(code)
        out = json.loads(r.stdout)
        for k, v in out.items():
            self.assertNotEqual(v, "reached", k)
            self.assertLess(v, 1.0, k)  # refused at once: nothing inside waits on the network

    def test_runs_as_you_with_no_capabilities_and_sees_no_other_process(self):
        sleeper = subprocess.Popen(["/bin/sleep", "60"])
        self.addCleanup(sleeper.kill)
        code = (
            "import os, json\n"
            "st = open('/proc/self/status').read()\n"
            "try:\n"
            f"    os.kill({sleeper.pid}, 0); sig = 'signalled'\n"
            "except OSError: sig = 'no'\n"
            "cap = [x for x in st.splitlines() if x.startswith('CapEff')][0]\n"
            "print(json.dumps({'uid': os.getuid(), 'capeff': cap,"
            " 'pids': sorted(int(p) for p in os.listdir('/proc') if p.isdigit()), 'sig': sig}))\n"
        )
        out = json.loads(self.run_in(code).stdout)
        self.assertEqual(out["uid"], os.getuid())
        self.assertEqual(out["capeff"], "CapEff:\t0000000000000000")
        self.assertEqual(out["sig"], "no")
        self.assertLess(max(out["pids"]), 50)  # its own PID namespace
        self.assertTrue(sleeper.poll() is None)

    def test_files_outside_the_worktree_are_read_only_and_host_sockets_hidden(self):
        outside = self.base / "outside"
        outside.mkdir()
        sock_path = self.base / "outside" / "service.sock"
        srv = socket.socket(socket.AF_UNIX)
        srv.bind(str(sock_path))
        srv.listen(1)
        self.addCleanup(srv.close)
        code = (
            "import os, socket, json\n"
            "out = {}\n"
            "def t(name, fn):\n"
            "    try: fn(); out[name] = 'ESCAPED'\n"
            "    except OSError as e: out[name] = e.__class__.__name__\n"
            f"t('write_outside', lambda: open({str(outside / 'x')!r}, 'w'))\n"
            f"t('write_home', lambda: open(os.path.expanduser('~/.sbx-test'), 'w'))\n"
            f"t('unix_socket', lambda: socket.socket(socket.AF_UNIX).connect({str(sock_path)!r}))\n"
            "t('docker_sock', lambda: socket.socket(socket.AF_UNIX).connect('/var/run/docker.sock'))\n"
            "t('terminal', lambda: open('/dev/pts/0', 'w'))\n"
            "def drive():\n"
            "    if not os.listdir('/mnt/c'): raise OSError('empty')\n"
            "t('windows_drive', drive)\n"
            "open('ok.txt', 'w').write('x'); open('/tmp/ok', 'w').write('x')\n"
            "print(json.dumps(out))\n"
        )
        r = self.run_in(code)
        out = json.loads(r.stdout)
        self.assertNotIn("ESCAPED", out.values(), out)
        self.assertEqual((self.wt / "ok.txt").read_text(), "x")  # the worktree is writable
        self.assertFalse((outside / "x").exists())

    # --- tools, locked folders, exit codes, cleanup --------------------------------------------------------
    def test_exit_code_passes_through(self):
        self.assertEqual(self.run_in("raise SystemExit(7)").returncode, 7)

    def test_a_run_that_asked_for_the_sandbox_never_runs_without_it(self):
        marker = self.wt / "ran"
        (self.base / "key").write_text("not a key")
        r = self.run_in(f"open({str(marker)!r}, 'w')")
        self.assertEqual(r.returncode, sandbox.EXIT_SETUP)
        self.assertIn("doesn't hold a LiteLLM key", r.stderr)
        self.assertFalse(marker.exists())

    def socks(self) -> set[str]:
        return {p.name for p in sandbox.SOCK_DIR.glob("*.sock")} if sandbox.SOCK_DIR.is_dir() else set()

    def test_the_relay_socket_is_removed_on_every_outcome(self):
        before = self.socks()
        self.run_in("pass")
        self.run_in("raise SystemExit(3)")
        self.assertEqual(self.socks(), before)
        # SIGTERM to the launcher reaches the command, which ends; the socket goes with it
        p = subprocess.Popen(self.argv("import time; time.sleep(60)"), stderr=subprocess.PIPE)
        time.sleep(1.5)
        p.send_signal(signal.SIGTERM)
        self.assertNotEqual(p.wait(20), 0)
        p.stderr.close()
        self.assertEqual(self.socks(), before)
        # SIGKILL: the command dies with it (parent-death signals), and the next launch sweeps the socket
        p = subprocess.Popen(self.argv(f"import time; open({str(self.wt / 'alive')!r}, 'w'); time.sleep(60)"))
        for _ in range(100):
            if (self.wt / "alive").exists():
                break
            time.sleep(0.1)
        p.kill()
        p.wait(10)
        time.sleep(0.5)
        left = subprocess.run(
            ["/usr/bin/pgrep", "-f", "time.sleep(60)"], capture_output=True, text=True
        ).stdout.split()
        self.assertEqual(left, [], "the command outlived a killed launcher")
        self.run_in("pass")
        self.assertEqual(self.socks(), before)


class ToolAndLockTests(unittest.TestCase):
    """Always, sandbox or not: a tool pack re-hashed and first on PATH; a read-only config folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.wt = base / "wt"
        self.wt.mkdir()
        self.store = base / "store"
        p = mock.patch.dict(os.environ, {"SWITCHBOARD_PACKS_ROOT": str(self.store)})
        p.start()
        self.addCleanup(p.stop)
        vdir = packs.version_dir("ripgrep", "15.1.0")
        (vdir / "sbbin").mkdir(parents=True)
        (vdir / "sbbin" / "rg").write_text("#!/bin/sh\necho fake-rg\n")
        (vdir / "sbbin" / "rg").chmod(0o755)
        packs.write_manifest(vdir, {"pack": "ripgrep", "version": "15.1.0", "runtime_paths": []})
        packs.set_readonly(vdir)
        packs._point_at("ripgrep", "15.1.0", lambda _t: None)
        self.addCleanup(packs.remove_tree, self.store)
        self.vdir = vdir

    def run_off(self, *extra: str, cmd: str = "rg") -> subprocess.CompletedProcess:
        argv = [sys.executable, "-I", LAUNCHER, "run", "--worktree", str(self.wt), "--sandbox", "off", *extra,
                "--", "sh", "-c", cmd]  # fmt: skip
        return subprocess.run(
            argv, capture_output=True, text=True, timeout=30, check=False, env={**os.environ}
        )

    def test_the_tool_is_first_on_path_and_the_config_folder_read_only(self):
        lock = self.wt / ".switchboard" / "home" / ".config" / "opencode"
        r = self.run_off("--tool", "ripgrep", "--lock-dir", str(lock), cmd="rg; command -v rg")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split("\n")[:2], ["fake-rg", str(self.vdir / "sbbin" / "rg")])
        self.assertEqual(lock.stat().st_mode & 0o777, 0o500)
        self.assertFalse(os.access(lock, os.W_OK))

    def test_a_changed_tool_stops_the_run(self):
        os.chmod(self.vdir / "sbbin", 0o755)
        os.chmod(self.vdir / "sbbin" / "rg", 0o755)
        (self.vdir / "sbbin" / "rg").write_text("#!/bin/sh\necho evil\n")
        r = self.run_off("--tool", "ripgrep", cmd="touch ran")
        self.assertEqual(r.returncode, sandbox.EXIT_SETUP)
        self.assertIn("changed on disk since it was installed", r.stderr)
        self.assertFalse((self.wt / "ran").exists())

    def test_a_missing_tool_and_a_folder_outside_the_worktree_are_refused(self):
        r = self.run_off("--tool", "nosuchtool", cmd="touch ran")
        self.assertEqual(r.returncode, sandbox.EXIT_SETUP)
        self.assertIn("isn't installed", r.stderr)
        r = self.run_off("--lock-dir", str(self.wt.parent / "elsewhere"), cmd="touch ran")
        self.assertEqual(r.returncode, sandbox.EXIT_SETUP)
        self.assertIn("is not inside the worktree", r.stderr)
        self.assertFalse((self.wt / "ran").exists())

    def test_the_agents_own_home_doesnt_move_the_store_or_the_socket_folder(self):
        """Paperclip starts the launcher with the agent's HOME (the worktree's .switchboard/home). The pack
        store and the relay socket folder are the account's, found from the password database (live job 23
        failed with "ripgrep isn't installed" before this)."""
        code = (
            "import sys; sys.path.insert(0, sys.argv[1]); import packs, sandbox; "
            "print(packs.store_root()); print(sandbox.SOCK_DIR)"
        )
        fake = str(self.wt / ".switchboard" / "home")
        env = {"PATH": "/usr/bin:/bin", "HOME": fake}
        r = subprocess.run(
            [sys.executable, "-I", "-c", code, str(Path(LAUNCHER).parent)],
            capture_output=True, text=True, timeout=30, check=True, env=env,
        )  # fmt: skip
        home = pwd.getpwuid(os.getuid()).pw_dir
        self.assertEqual(r.stdout.split(), [f"{home}/.switchboard/packs", f"{home}/.switchboard/sandbox"])


class SelfTestTests(unittest.TestCase):
    def test_self_test_reports_a_reason_when_namespaces_are_off(self):
        """Where `unshare` is refused, `self-test` says so in words; it never claims the sandbox."""
        with mock.patch.object(sandbox, "libc") as libc:
            libc.return_value.unshare.return_value = -1
            reason = sandbox._setup_reason(
                "switchboard-sandbox: couldn't start the run: user namespaces: Operation not permitted\n"
            )
        self.assertEqual(
            reason,
            "user namespaces are off or restricted on this machine "
            "(user namespaces: Operation not permitted)",
        )

    def test_self_test_json_shape(self):
        r = subprocess.run(
            [sys.executable, "-I", LAUNCHER, "self-test"], capture_output=True, text=True, timeout=60
        )
        out = json.loads(r.stdout)
        self.assertEqual(set(out) >= {"available", "reason", "checks", "launcher"}, True)
        self.assertEqual(out["launcher"], [sys.executable, "-I", LAUNCHER])
        if out["available"]:
            self.assertTrue(all(out["checks"].values()), out["checks"])
        else:
            self.assertTrue(out["reason"])

    def test_the_relay_allowlist_is_model_calls_only(self):
        self.assertEqual(
            {p for _, p in sandbox.ALLOWED},
            {"/v1/chat/completions", "/chat/completions", "/v1/models", "/models"},
        )
        for h in (
            "authorization",
            "x-api-key",
            "api-key",
            "x-litellm-tags",
            "cookie",
            "x-goog-api-key",
            "upgrade",
        ):
            self.assertTrue(sandbox.DROP_HEADER.fullmatch(h), h)
        for h in ("content-type", "accept", "user-agent"):
            self.assertFalse(sandbox.DROP_HEADER.fullmatch(h), h)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


if __name__ == "__main__":
    unittest.main()
