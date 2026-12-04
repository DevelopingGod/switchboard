"""Local images (M5a, ADR 0025): the image-model pack's install, integrity checks, removal and a generation.

Run: python3 -m unittest discover -s services/hostprobe/tests

No Windows here: SWITCHBOARD_WIN_ROOT points the "Windows side" at a temp folder (which also turns off the
interop/GPU checks), downloads come from an in-memory table, and the "sd-cli.exe" run is a fake process that
writes PNG files where the real one would.
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hostprobe  # noqa: E402
import imagegen  # noqa: E402

EXE = b"MZ fake sd-cli"
DLL = b"MZ fake dll"
WEIGHTS = b"GGUF" + b"\x00" * 2000
VAE = b"safetensors" * 50


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def make_zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in members.items():
            z.writestr(n, d)
    return buf.getvalue()


ZIP = make_zip({"sd-cli.exe": EXE, "ggml.dll": DLL, "sd-server.exe": b"never kept"})
URLS = {
    "https://x.test/sd.zip": ZIP,
    "https://x.test/w.gguf": WEIGHTS,
    "https://x.test/vae.safetensors": VAE,
}


def lock() -> dict:
    return {
        "lock_version": 1,
        "kind": "image-model",
        "id": "fake-model",
        "name": "Fake model",
        "summary": "test",
        "version": "1-abc",
        "platform": "windows_x86_64",
        "runtime": [
            {
                "url": "https://x.test/sd.zip",
                "name": "sd.zip",
                "sha256": sha(ZIP),
                "size": len(ZIP),
                "licence": "MIT",
                "members": {
                    "ggml.dll": {"sha256": sha(DLL), "size": len(DLL)},
                    "sd-cli.exe": {"sha256": sha(EXE), "size": len(EXE)},
                },
            }
        ],
        "files": [
            {
                "role": "diffusion",
                "flag": "--diffusion-model",
                "name": "w.gguf",
                "url": "https://x.test/w.gguf",
                "sha256": sha(WEIGHTS),
                "size": len(WEIGHTS),
                "licence": "Apache-2.0",
                "source": "hf",
            },
            {
                "role": "VAE",
                "flag": "--vae",
                "name": "vae.safetensors",
                "url": "https://x.test/vae.safetensors",
                "sha256": sha(VAE),
                "size": len(VAE),
                "licence": "Apache-2.0",
                "source": "hf",
            },
        ],
        "run": {"args": ["--cfg-scale", "1.0"], "steps": 4, "timeout_s": 30},
    }


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def fake_urlopen(req, timeout=None):
    return FakeResponse(URLS[req.full_url])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.packs, self.win, self.data = root / "packs", root / "win", root / "data"
        (self.packs / "fake-model").mkdir(parents=True)
        (self.packs / "fake-model" / "model.lock.json").write_text(json.dumps(lock()))
        self.env = mock.patch.dict(
            os.environ,
            {
                "SWITCHBOARD_PACKS_DIR": str(self.packs),
                "SWITCHBOARD_WIN_ROOT": str(self.win),
                "SWITCHBOARD_DATA_DIR": str(self.data),
            },
        )
        self.env.start()
        self.net = mock.patch.object(imagegen.urllib.request, "urlopen", side_effect=fake_urlopen)
        self.net.start()
        imagegen._verified.clear()
        self.log: list[str] = []

    def tearDown(self):
        self.net.stop()
        self.env.stop()
        for p in Path(self.tmp.name).rglob("*"):
            if p.is_file():
                p.chmod(0o644)
        self.tmp.cleanup()

    def install(self):
        return imagegen.install("fake-model", self.log.append, lambda d, t: None)


class InstallTest(Base):
    def test_install_status_remove(self):
        st = imagegen.status("fake-model")
        self.assertFalse(st["installed"])
        self.assertEqual(st["download_bytes"], len(ZIP) + len(WEIGHTS) + len(VAE))
        self.assertEqual({f["licence"] for f in st["files"]}, {"Apache-2.0", "MIT"})
        st = self.install()
        self.assertTrue(st["installed"], st)
        vdir = self.win / "models" / "fake-model" / "1-abc"
        self.assertEqual(sorted(p.name for p in (vdir / "bin").iterdir()), ["ggml.dll", "sd-cli.exe"])
        self.assertFalse((vdir / "download").exists())  # the zip is gone
        for p in [*(vdir / "bin").iterdir(), *(vdir / "weights").iterdir()]:
            self.assertEqual(p.stat().st_mode & 0o222, 0, p)  # read-only
        self.assertTrue(any("sha256 matches" in line for line in self.log))
        # installing again reuses what is there
        self.log.clear()
        self.install()
        self.assertTrue(any("already here" in line for line in self.log))
        self.assertEqual(imagegen.remove("fake-model"), {"id": "fake-model", "removed": True})
        self.assertEqual(imagegen.remove("fake-model"), {"id": "fake-model", "removed": False})
        self.assertFalse(imagegen.status("fake-model")["installed"])

    def test_bad_download_keeps_nothing(self):
        URLS["https://x.test/w.gguf"] = b"GGUF" + b"\x01" * 2000
        try:
            with self.assertRaises(imagegen.ImageError) as e:
                self.install()
            self.assertIn("sha256", e.exception.message)
            self.assertEqual(list((self.win / "models" / "fake-model" / "1-abc" / "weights").iterdir()), [])
        finally:
            URLS["https://x.test/w.gguf"] = WEIGHTS

    def test_tampered_code_is_caught(self):
        self.install()
        exe = self.win / "models" / "fake-model" / "1-abc" / "bin" / "sd-cli.exe"
        exe.chmod(0o644)
        exe.write_bytes(b"MZ evil sd-cli")  # same size, different bytes
        self.assertIn("doesn't match", imagegen.check(imagegen.load_lock("fake-model")))

    def test_not_enough_disk(self):
        with mock.patch.object(imagegen, "free_bytes", return_value=10):
            with self.assertRaises(imagegen.ImageError) as e:
                self.install()
        self.assertEqual(e.exception.status, 507)
        self.assertIn("not enough free disk", e.exception.message)

    def test_unsupported_platform(self):
        with (
            mock.patch.dict(os.environ, {"SWITCHBOARD_WIN_ROOT": ""}),
            mock.patch.object(imagegen, "INTEROP", Path("/nonexistent")),
        ):
            st = imagegen.status("fake-model")
        self.assertFalse(st["supported"])
        self.assertIn("Windows only for now", st["reason"])

    def test_bad_ids(self):
        for bad in ("../x", "", "A", None):
            with self.assertRaises(imagegen.ImageError):
                imagegen.load_lock(bad)


class FakeProc:
    """Stands in for sd-cli.exe: reads the prompt file, writes `-b` PNGs at `-o`."""

    def __init__(self, argv, cwd=None, **kw):
        self.argv = argv
        a = dict(zip(argv[1::2], argv[2::2], strict=False))
        FakeProc.last = self
        self.prompt = Path(a["--prompt-file"]).read_text()
        out = a["-o"]
        for i in range(1, int(a["-b"]) + 1):
            Path(out.replace("%d", str(i))).write_bytes(b"\x89PNG fake " + str(i).encode())
        self.stdout = io.StringIO("[I] sampling completed\n")
        self.returncode = 0

    def wait(self):
        return 0

    def kill(self):
        pass


class GenerateTest(Base):
    def test_generate(self):
        self.install()
        body = {
            "prompt": 'a fox; rm -rf / "quoted"',
            "width": 768,
            "height": 768,
            "count": 2,
            "steps": 4,
            "seed": 7,
        }
        res = imagegen.generate("fake-model", body, "run-12345", self.log.append, runner=FakeProc)
        self.assertEqual(res["files"], ["1.png", "2.png"])
        out = self.data / "media" / "incoming" / "run-12345"
        self.assertEqual(oct(out.stat().st_mode & 0o777), "0o700")
        self.assertEqual(oct((out / "1.png").stat().st_mode & 0o777), "0o600")
        argv = FakeProc.last.argv
        self.assertNotIn(body["prompt"], " ".join(argv))  # through a file, never the command line
        self.assertEqual(FakeProc.last.prompt, body["prompt"])
        self.assertIn("--diffusion-model", argv)
        self.assertNotIn("sd-server", " ".join(argv))
        self.assertFalse((self.win / "tmp" / "run-12345").exists())  # the Windows temp folder is gone

    def test_rejects_bad_requests(self):
        for bad in (
            {"prompt": ""},
            {"prompt": "x", "width": 770, "height": 768, "count": 1, "steps": 4},
            {"prompt": "x", "width": 768, "height": 768, "count": 5, "steps": 4},
            {"prompt": "x" * 2001, "width": 768, "height": 768, "count": 1, "steps": 4},
        ):
            with self.assertRaises(imagegen.ImageError):
                imagegen.check_request(bad)

    def test_not_installed(self):
        body = {"prompt": "x", "width": 512, "height": 512, "count": 1, "steps": 4}
        with self.assertRaises(imagegen.ImageError) as e:
            imagegen.generate("fake-model", body, "run-x1", self.log.append, runner=FakeProc)
        self.assertIn("install", e.exception.message)

    def test_failed_run_is_plain(self):
        self.install()

        class Boom(FakeProc):
            def __init__(self, argv, **kw):
                self.argv = argv
                self.stdout = io.StringIO("[E] CUDA error: out of memory\n")

            def wait(self):
                return 1

        body = {"prompt": "x", "width": 512, "height": 512, "count": 1, "steps": 4}
        with self.assertRaises(imagegen.ImageError) as e:
            imagegen.generate("fake-model", body, "run-x2", self.log.append, runner=Boom)
        self.assertIn("out of memory", e.exception.message)

    def test_sweep(self):
        d = self.data / "media" / "incoming" / "old-run"
        d.mkdir(parents=True)
        os.utime(d, (1, 1))
        self.assertEqual(imagegen.sweep_incoming(), 1)


class ManagerTest(Base):
    def test_one_at_a_time(self):
        started = []

        def slow_generate(pid, body, run_id, log, cancelled):
            started.append(run_id)
            import time

            for _ in range(100):
                if cancelled():
                    raise imagegen.ImageError(499, "cancelled")
                time.sleep(0.01)
            return {"run_id": run_id, "files": []}

        m = hostprobe.ImageManager(generate_fn=slow_generate)
        body = {"prompt": "x", "width": 512, "height": 512, "count": 1, "steps": 4}
        t = m.generate("fake-model", body)
        with self.assertRaises(hostprobe.InstallError) as e:
            m.generate("fake-model", body)
        self.assertEqual(e.exception.status, 429)
        m.cancel_task(t["id"])
        import time

        for _ in range(200):
            if m.task(t["id"])["state"] != "running":
                break
            time.sleep(0.01)
        self.assertEqual(m.task(t["id"])["state"], "failed")


if __name__ == "__main__":
    unittest.main()
