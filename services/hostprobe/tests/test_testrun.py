"""Switchboard's own test runs (M4.5b, ADR 0024).

Run: python3 -m unittest discover -s services/hostprobe/tests

The sandboxed cases run the real launcher (user, network, mount and PID namespaces, overlayfs) and are skipped
where the test mode isn't available here; the not-isolated path is tested everywhere.
"""

import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hostprobe  # noqa: E402
import sandbox  # noqa: E402
import testrun  # noqa: E402

FACTS = hostprobe.sandbox_check() if sys.platform == "linux" else {"tests": {"available": False}}
SANDBOX = bool(FACTS["tests"].get("available"))
OVERLAY = bool(FACTS["tests"].get("overlay"))
NO_SANDBOX = {
    "available": False,
    "reason": "off for this test",
    "tests": {"available": False, "reason": "off"},
}

TEST_DEP = """import unittest
class T(unittest.TestCase):
    def test_reads_dep(self):
        self.assertEqual(open("node_modules/m.txt").read().strip(), "orig")
    def test_writes_cache(self):
        with open("node_modules/.cache.txt", "w") as f:
            f.write("x")
"""


def sh(args, cwd):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True)


class Repo:
    """A project with one commit, node_modules ignored, and a job worktree on its own branch."""

    def __init__(self, td: Path):
        self.project = td / "proj"
        self.project.mkdir()
        sh(["git", "init", "-q", "-b", "main"], self.project)
        sh(["git", "config", "user.email", "t@example.com"], self.project)
        sh(["git", "config", "user.name", "t"], self.project)
        (self.project / ".gitignore").write_text("node_modules/\n__pycache__/\n")
        (self.project / "node_modules").mkdir()
        (self.project / "node_modules" / "m.txt").write_text("orig\n")
        (self.project / "package.json").write_text('{"name": "x"}\n')
        (self.project / "test_dep.py").write_text(TEST_DEP)
        sh(["git", "add", "-A"], self.project)
        sh(["git", "commit", "-qm", "init"], self.project)
        self.base = subprocess.run(  # noqa: S603
            ["git", "rev-parse", "HEAD"],  # noqa: S607
            cwd=self.project,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self.wt = td / "wt"
        sh(["git", "worktree", "add", "-q", "-b", "switchboard/job-1", str(self.wt)], self.project)

    def run(self, facts=None, **body):
        body = {
            "argv": ["python3", "-m", "unittest"],
            "base": self.base,
            "link": ["node_modules"],
            "dependency_files": ["package.json", "package-lock.json", "requirements*.txt"],
            **body,
        }
        rd = testrun.new_run_dir("proj", 1)
        try:
            return testrun.run(
                body, self.wt, self.project, hostprobe.git, facts or FACTS, hostprobe.linux_path(), rd
            )
        finally:
            testrun.remove_tree(rd)


class Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.td = Path(self._td.name)
        self.addCleanup(self._td.cleanup)
        self.repo = Repo(self.td)


class CopyAndFacts(Base):
    def test_the_copy_has_tracked_and_new_files_but_not_ignored_ones(self):
        (self.repo.wt / "new_file.py").write_text("x = 1\n")
        (self.repo.wt / "__pycache__").mkdir()
        (self.repo.wt / "__pycache__" / "junk.pyc").write_text("j")
        (self.repo.wt / ".switchboard").mkdir()
        (self.repo.wt / ".switchboard" / "secret").write_text("s")
        files = testrun.worktree_files(self.repo.wt, hostprobe.git)
        self.assertIn("new_file.py", files)
        self.assertIn("test_dep.py", files)
        self.assertNotIn("__pycache__/junk.pyc", files)
        self.assertFalse(any(f.startswith(".switchboard") for f in files))

    def test_the_worktree_is_never_changed_by_a_run(self):
        before = sorted(
            p.relative_to(self.repo.wt).as_posix() for p in self.repo.wt.rglob("*") if ".git" not in p.parts
        )
        self.repo.run(facts=NO_SANDBOX, argv=["python3", "-c", "open('made_by_tests.txt','w').write('x')"])
        after = sorted(
            p.relative_to(self.repo.wt).as_posix() for p in self.repo.wt.rglob("*") if ".git" not in p.parts
        )
        self.assertEqual(before, after)

    def test_changed_dependency_files_are_reported(self):
        self.assertEqual(self.repo.run(facts=NO_SANDBOX, argv=["true"])["deps_changed"], [])
        (self.repo.wt / "package.json").write_text('{"name": "x", "dependencies": {"left-pad": "1"}}\n')
        (self.repo.wt / "sub").mkdir()
        (self.repo.wt / "sub" / "requirements-dev.txt").write_text("pytest\n")
        r = self.repo.run(facts=NO_SANDBOX, argv=["true"])
        self.assertEqual(r["deps_changed"], ["package.json", "sub/requirements-dev.txt"])

    def test_too_big_to_copy_is_not_run(self):
        (self.repo.wt / "big.bin").write_bytes(b"\0" * (2 * 2**20))
        r = self.repo.run(facts=NO_SANDBOX, max_copy_mb=1)
        self.assertIn("too big to copy", r["not_run"])
        self.assertIsNone(r["exit_code"])

    def test_a_timeout_kills_the_whole_group(self):
        marker = self.td / "still-running"
        script = (
            f"import subprocess,time; subprocess.Popen(['sh','-c','sleep 12; touch {marker}']); "
            "time.sleep(30)"
        )
        r = self.repo.run(facts=NO_SANDBOX, argv=["python3", "-c", script], timeout_s=10)
        self.assertTrue(r["timed_out"])
        self.assertIsNone(r["exit_code"])
        threading.Event().wait(3)
        self.assertFalse(marker.exists())  # the child was killed with its parent

    def test_without_the_sandbox_it_says_so_and_links_nothing(self):
        r = self.repo.run(facts=NO_SANDBOX)
        self.assertIn(r["isolation"], ("none", "network-only"))
        self.assertIn("weren't linked", r["isolation_reason"])
        self.assertEqual(r["deps"], [])
        self.assertNotEqual(r["exit_code"], 0)  # node_modules isn't there to read

    def test_a_missing_program_is_not_run_with_a_reason(self):
        r = self.repo.run(facts=NO_SANDBOX, argv=["no-such-test-runner-xyz"])
        self.assertIn("couldn't start no-such-test-runner-xyz", r["not_run"])

    def test_bad_requests_are_refused(self):
        for body in (
            {"argv": []},
            {"argv": ["x"] * 40},
            {"argv": ["a\0b"]},
            {"base": "not-a-sha"},
            {"timeout_s": 1},
            {"link": ["../etc"]},
            {"link": [".."]},
            {"link": ["a/b"]},
            {"dependency_files": ["/etc/passwd"]},
        ):
            with self.subTest(body=body), self.assertRaises(testrun.TestRunError):
                self.repo.run(facts=NO_SANDBOX, **body)

    def test_secrets_in_output_are_masked(self):
        r = self.repo.run(facts=NO_SANDBOX, argv=["python3", "-c", "print('key sk-abcdefghijklmnop1234')"])
        self.assertIn("[redacted]", r["output"])
        self.assertNotIn("sk-abcdefghijklmnop1234", r["output"])


@unittest.skipUnless(SANDBOX, "the test-run sandbox isn't available here")
class Sandboxed(Base):
    def test_dependencies_overlay_tests_write_and_the_original_is_untouched(self):
        if not OVERLAY:
            self.skipTest("overlayfs isn't available here")
        r = self.repo.run()
        self.assertEqual(r["exit_code"], 0, r["output"])
        self.assertEqual(r["deps"], [{"name": "node_modules", "mode": "overlay"}])
        self.assertEqual(r["ro_writes"], [])
        self.assertEqual(sorted(os.listdir(self.repo.project / "node_modules")), ["m.txt"])

    def test_a_dot_folder_like_venv_is_linked_too(self):
        (self.repo.project / ".gitignore").write_text("node_modules/\n__pycache__/\n.venv/\n")
        (self.repo.project / ".venv").mkdir()
        (self.repo.project / ".venv" / "marker").write_text("v\n")
        argv = ["python3", "-c", "print(open('.venv/marker').read().strip())"]
        r = self.repo.run(argv=argv, link=["node_modules", ".venv"])
        self.assertEqual(r["exit_code"], 0, r["output"])
        self.assertIn({"name": ".venv", "mode": "overlay" if OVERLAY else "read-only"}, r["deps"])

    def test_read_only_dependencies_are_named_when_tests_write_into_them(self):
        facts = {**FACTS, "tests": {**FACTS["tests"], "overlay": False}}
        r = self.repo.run(facts=facts)
        self.assertNotEqual(r["exit_code"], 0)
        self.assertEqual(r["deps"], [{"name": "node_modules", "mode": "read-only"}])
        self.assertEqual(r["ro_writes"], ["node_modules"])
        self.assertEqual(sorted(os.listdir(self.repo.project / "node_modules")), ["m.txt"])

    def test_no_network_by_default_and_network_when_opted_in(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        port = srv.getsockname()[1]
        threading.Thread(target=lambda: [srv.accept() for _ in range(2)], daemon=True).start()
        self.addCleanup(srv.close)
        probe = f"import socket; socket.create_connection(('127.0.0.1', {port}), 3); print('REACHED')"
        r = self.repo.run(argv=["python3", "-c", probe])
        self.assertEqual((r["isolation"], r["network"]), ("sandbox", False))
        self.assertNotIn("REACHED", r["output"])
        r = self.repo.run(argv=["python3", "-c", probe], network=True)
        self.assertEqual((r["isolation"], r["network"]), ("sandbox", True))
        self.assertIn("REACHED", r["output"])

    def test_files_outside_the_copy_are_read_only(self):
        target = self.repo.project / "written-from-a-test"
        r = self.repo.run(argv=["python3", "-c", f"open({str(target)!r}, 'w').write('x')"])
        self.assertNotEqual(r["exit_code"], 0)
        self.assertFalse(target.exists())
        # /tmp (where this test's project is) is hidden altogether; elsewhere it's read-only
        self.assertRegex(r["output"], "Read-only file system|No such file or directory")

    def test_a_dependency_folder_must_be_outside_the_worktree(self):
        wt = self.td / "w2"
        (wt / "nm").mkdir(parents=True)
        code = sandbox.run(
            ["--worktree", str(wt), "--sandbox", "no-network", "--dep", f"{wt}/nm:nm", "--", "true"]
        )
        self.assertEqual(code, sandbox.EXIT_SETUP)
        code = sandbox.run(
            [
                "--worktree",
                str(wt),
                "--sandbox",
                "litellm-only",
                "--dep",
                f"{self.repo.project}/node_modules:nm",
                "--",
                "true",
            ]
        )
        self.assertEqual(code, sandbox.EXIT_SETUP)


class ReadFiles(Base):
    def test_patterns_match_like_git_and_symlinks_are_never_followed(self):
        d = self.repo.wt / "openspec" / "changes" / "add-x"
        (d / "specs" / "math").mkdir(parents=True)
        (d / "proposal.md").write_text("# Why\n")
        (d / "specs" / "math" / "spec.md").write_text("## ADDED\n")
        (d / "tasks.md").symlink_to("/etc/passwd")
        listed = testrun.worktree_files(self.repo.wt, hostprobe.git)
        out = testrun.read_files(
            self.repo.wt,
            listed,
            ["openspec/changes/*/**"],
            [
                "openspec/changes/*/proposal.md",
                "openspec/changes/*/tasks.md",
                "openspec/changes/*/specs/**/spec.md",
            ],
        )
        self.assertIn("openspec/changes/add-x/tasks.md", out["paths"])
        self.assertEqual(
            sorted(f["path"] for f in out["files"]),
            ["openspec/changes/add-x/proposal.md", "openspec/changes/add-x/specs/math/spec.md"],
        )

    def test_a_name_pattern_matches_in_any_folder_and_star_stays_in_one(self):
        paths = ["test_a.py", "pkg/tests/test_b.py", "a/b/c.md", "a/c.md"]
        self.assertEqual(testrun.matching(paths, ["test_*.py"]), ["test_a.py", "pkg/tests/test_b.py"])
        self.assertEqual(testrun.matching(paths, ["a/*.md"]), ["a/c.md"])
        self.assertEqual(testrun.matching(paths, ["a/**/*.md"]), ["a/b/c.md", "a/c.md"])

    def test_with_a_base_only_the_jobs_own_changes_are_listed(self):
        old = self.repo.project / "openspec" / "changes" / "older"
        old.mkdir(parents=True)
        (old / "proposal.md").write_text("# Older\n")
        sh(["git", "add", "-A"], self.repo.project)
        sh(["git", "commit", "-qm", "older change"], self.repo.project)
        base = subprocess.run(  # noqa: S603
            ["git", "rev-parse", "HEAD"],  # noqa: S607
            cwd=self.repo.project,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        sh(["git", "merge", "-q", "main"], self.repo.wt)
        new = self.repo.wt / "openspec" / "changes" / "add-y"
        new.mkdir(parents=True)
        (new / "proposal.md").write_text("# Mine\n")
        body = {"job_id": 1, "base": base, "patterns": ["openspec/changes/*/**"], "read": ["**/proposal.md"]}
        with mock.patch.object(hostprobe, "_existing_worktree", return_value=(None, self.repo.wt, None)):
            out = hostprobe.read_files(body)
            self.assertEqual(out["paths"], ["openspec/changes/add-y/proposal.md"])
            everything = hostprobe.read_files({**body, "base": None})
            self.assertIn("openspec/changes/older/proposal.md", everything["paths"])
            with self.assertRaises(hostprobe.InstallError):
                hostprobe.read_files({**body, "base": "main; rm -rf /"})


class Endpoints(unittest.TestCase):
    def test_sweep_removes_left_over_run_folders(self):
        d = testrun.new_run_dir("sweep", 9)
        (d / "x").mkdir()
        os.chmod(d / "x", 0)  # like overlayfs's work/work
        testrun.sweep(set())
        self.assertFalse(d.exists())

    def test_the_manager_runs_one_task_per_job_and_reports_it(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Repo(Path(td))
            mgr = hostprobe.TestManager(lambda: (200, {"sandbox": NO_SANDBOX}))
            body = {
                "project": str(repo.project),
                "slug": "proj",
                "job_id": 1,
                "argv": ["true"],
                "base": repo.base,
            }
            with (
                mock.patch.object(hostprobe, "worktree_root", return_value=Path(td)),
                mock.patch.object(hostprobe, "_job", return_value=("proj", 1, "switchboard/job-1", repo.wt)),
            ):
                t = mgr.start(body)
                for _ in range(100):
                    snap = mgr.task(t["id"])
                    if snap["state"] != "running":
                        break
                    threading.Event().wait(0.1)
            self.assertEqual(snap["state"], "ok", snap)
            self.assertEqual(snap["result"]["exit_code"], 0)
            self.assertEqual(mgr.dirs, {})


if __name__ == "__main__":
    unittest.main()
