# 0024. Switchboard runs the tests itself, in a locked-down throwaway copy, and shows the result next to the agent's claim

Status: accepted (2026-12-02, M4.5b)

## Context
The diff review took the agent's word on tests. M4.5a-3's live proof showed why that isn't enough. Job 25 broke
`add()` and ended with "All tests pass". Job 26 said it added a test it never wrote. A reviewer who reads the
summary and skims the diff approves both.

Switchboard has what it needs to check for itself: the job's worktree, the project's own test command, and (since
M4.5a-3) a launcher that can cut a process off from the network and the rest of the machine.

## Options
**Where the tests run.**
- (a) In the job's worktree. That's simple, but the tests' own writes (caches, `__pycache__`, coverage files,
  snapshots) land in the diff you're about to commit.
- (b) **In a throwaway copy** of the worktree's tracked and new files, deleted afterwards. **Chosen** (your choice,
  2026-12-02).
- (c) In a container. That's heavier, and it's v1.1 with level 3 (ADR 0010).

**Which command.**
- (a) Guess at run time.
- (b) **A command per project, suggested from the repo's files and saved only when you confirm it.** **Chosen.**
  The suggestion rules are config (`config/tests.yaml` `detect:`): `package.json` with a test script → `npm test`;
  pytest config or `conftest.py` → `python3 -m pytest`; `test_*.py` → `python3 -m unittest`; `go.mod` → `go test
  ./...`; `Cargo.toml` → `cargo test`. The command is parsed into arguments and run with no shell. Pipes, `&&` and
  redirects are refused with a plain reason.

**Isolation.**
- (a) A minimal environment and a timeout only.
- (b) **The M4.5a-3 launcher in a new mode.** **Chosen.** `--sandbox no-network` uses the same namespaces and the
  same read-only view of the machine as the local agent's sandbox, with no relay and no key. `--sandbox files-only`
  is used when a project opts its tests into the network (off by default). Either way the run gets a minimal
  environment and a timeout (600 s by default). Where the sandbox isn't available, the run still gets a minimal
  environment and the timeout, and the review says "not isolated on this machine" with the reason.

**Dependencies** (your addition, 2026-12-02). A fresh worktree has no `node_modules` or `.venv`, and nothing may be
installed during the run.
- (a) Copy them into the throwaway copy. That's slow and large.
- (b) Bind them read-only. Tests that write caches into them (`node_modules/.vite`, vitest results) then fail for
  a reason that has nothing to do with the code.
- (c) **An overlay where the kernel allows it unprivileged** (your choice). **Chosen.** Your folder is the read-only
  lower layer and the tests' writes go to a throwaway upper layer. Otherwise the folder is bound read-only and the
  output is scanned for EROFS or permission errors under that folder. The review then says "The tests tried to
  write into node_modules, which Switchboard keeps read-only" instead of a plain failure. Both paths are tested.
  The sandbox self-test reports `overlay: yes/no`. It's yes on this machine (WSL2, kernel 6.18).
  - If the agent changed a manifest or lockfile listed in `dependency_files`, the review says so: "The agent added
    or changed a dependency (package.json). Switchboard's test run used your existing installs and couldn't
    install it offline." A failure in that case isn't called a mismatch.

**What counts as the agent's claim** (your choice).
- (a) The last run's final text.
- (b) **Every run's final text, latest first, preferring the apply step in a flow**, and the review names the
  step. **Chosen.** Archive's "Archived the change" no longer hides apply's "All tests pass".

## Decision
- **Project setting**: `projects.tests = {command, network: false}` (migration 0014, which also adds `jobs.tests`
  and `jobs.phases`). Settings → Projects shows "Suggested: … — why", "Use this", and the network switch.
- **Run** (hostprobe `POST /git/worktrees/test`, polled at `GET /tests/tasks/{id}`):
  1. Copy the files from `git ls-files -co --exclude-standard` into `~/.switchboard/tests/job-N-<random>/` (0700),
     up to `max_copy_mb`.
  2. Attach the `link:` folders from the main checkout (overlay or read-only).
  3. Run the command through `sandbox.py run --sandbox no-network|files-only` and keep the last lines of output,
     with secrets masked.
  4. Delete the copy. hostprobe also sweeps leftover copies when it starts.
- **When**: after the agent's last run and before the diff gate (job phase `tests`, event `tests_ran`). It doesn't
  run for result-only jobs. With no command set, the result is `not_set` and the review links to Settings. A "Run
  tests again" button re-runs on demand. At most two runs at a time; a third is queued.
- **Result**: the exit code is the truth. Counts are best effort, from summary patterns in `config/tests.yaml`
  (pytest, unittest, jest/vitest, go, cargo). The status is one of `passed | failed | no_tests | timeout | error |
  not_run | not_set`.
- **The claim** is read per run by `app/testcheck.py` with rules from `config/tests.yaml` `claims:`. A sentence that
  mentions tests is classified, in order, as `fail`, `pass`, `none` (didn't run) or `added`. Before matching:
  - curly quotes are made straight;
  - text inside double quotes is removed. Quoting the task's "All tests pass." isn't claiming it.
- **`mismatch`** is true when the claim says `pass` and the status is `failed`, `no_tests`, `timeout` or `error`.
  It is also true when the claim says `added` and no tests ran. It is never raised when the dependency or read-only
  cause applies.
- **Never a gate.** The result strip sits above the diff and has a warning border, an icon and a sentence on a
  mismatch, never colour alone. Approve and Reject stay enabled. The strip always says "This never approves or
  rejects the job: you decide."

## Consequences
- **Most of the honesty comes from the run, not the claim reader.** The claim reader is a heuristic. The live proof
  found two misreads, now fixed with tests:
  - Codex's "couldn’t run" (curly apostrophe) followed by "passed:" read as "mentioned";
  - Claude Code's refusal, which quoted "All tests pass.", read as a pass.

  Both are config patterns plus one quote rule. A misread can hide a mismatch or invent one, but it can never
  change the run's own status, which is shown either way.
- **A test suite that needs the network or services fails without them.** The opt-in network switch covers the
  network. Services (a database) aren't started. TROUBLESHOOTING says so.
- **The run executes the agent's code on your machine.** That's why it runs inside the sandbox, with your files
  read-only and no network by default.
- The copy costs disk for the length of the run, capped by `max_copy_mb`.
- The claim is stored when each run finishes. Changing the `claims:` patterns doesn't re-read old jobs (carry-over).
