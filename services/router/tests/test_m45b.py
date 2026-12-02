"""M4.5b (ADRs 0023-0024): each workflow step on its own agent, Switchboard's own test run next to what the
agent said, proposal cards and the composer chip. hostprobe is faked (its own tests run the real sandbox)."""

import json

import httpx
import pytest
from sqlalchemy import select

from app import jobs, testcheck
from app.agents import load_agents
from app.models import JobEvent, Project
from app.packs import service as packs
from tests.conftest import ADMIN
from tests.test_jobs import HP, add_project, get, step
from tests.test_packs import PackHost, pfakes  # noqa: F401 - the fixture

CHANGE = "openspec/changes/add-multiply/"
PROPOSAL = "## Why\nWe need multiply.\n\n## What Changes\n- add `multiply(a, b)`\n"
TASKS = "## 1. Code\n- [x] 1.1 Add multiply\n- [ ] 1.2 Add a test\n"
FAILED = (
    "F.\n"
    + "=" * 20
    + "\nFAIL: test_multiply\n"
    + "-" * 20
    + "\nRan 2 tests in 0.001s\n\nFAILED (failures=1)\n"
)


class M45bHost(PackHost):
    """PackHost plus the M4.5b routes: file reads (cards, suggestion) and the test task."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.files: dict[str, str] = {}  # what /git/files sees (a job's changes, or the main checkout)
        self.file_calls: list[dict] = []
        self.test_runs: list[dict] = []
        self.test_result: dict = {"exit_code": 0, "output": "Ran 2 tests in 0.001s\n\nOK\n"}
        self.test_state = "ok"
        self.busy = False

    def install(self, m):
        super().install(m)
        m.post(f"{HP}/git/files").mock(side_effect=self._files)
        m.post(f"{HP}/git/worktrees/test").mock(side_effect=self._test)
        m.get(url__regex=rf"{HP}/tests/tasks/").mock(side_effect=self._task_get)

    def _files(self, r):
        b = json.loads(r.content)
        self.file_calls.append(b)
        paths = packs.glob_match(sorted(self.files), b["patterns"])
        read = packs.glob_match(paths, b.get("read") or [])
        return httpx.Response(
            200,
            json={
                "paths": paths,
                "more": False,
                "files": [{"path": p, "text": self.files[p], "truncated": False, "mtime": 1} for p in read],
            },
        )

    def _test(self, r):
        if self.busy:
            return httpx.Response(429, json={"error": "two test runs are going already"})
        self.test_runs.append(json.loads(r.content))
        return httpx.Response(200, json={"id": f"x{len(self.test_runs)}", "state": "running"})

    def _task_get(self, r):
        tid = r.url.path.rsplit("/", 1)[1]
        res = {
            "argv": self.test_runs[-1]["argv"],
            "network": False,
            "timed_out": False,
            "deps_changed": [],
            "deps": [],
            "ro_writes": [],
            "isolation": "sandbox",
            "not_run": None,
            **self.test_result,
        }
        return httpx.Response(200, json={"id": tid, "state": self.test_state, "result": res})


@pytest.fixture
def hfakes(mock_http, litellm):
    from tests.test_jobs import FakePaperclip  # noqa: PLC0415

    pc, host = FakePaperclip(), M45bHost()
    pc.install(mock_http)
    host.install(mock_http)
    packs.forget_installed()
    return pc, host


async def _openspec(client, pid, hosts=("claude-code", "codex"), routes=None):
    body = {"enabled": True, "hosts": list(hosts)}
    if routes is not None:
        body["routes"] = routes
    r = await client.put(f"/projects/{pid}/packs", json={"packs": {"openspec": body}}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["packs"]["openspec"]


async def _flow_job(client, pid, prompt="Add multiply(a, b)") -> int:
    r = await client.post(
        "/jobs",
        json={
            "prompt": prompt,
            "project_id": pid,
            "agent": "claude-code",
            "autonomy": 1,
            "flow": "openspec.change",
        },
        headers=ADMIN,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _say(pc, rid: str, text: str) -> None:
    """Finish a run whose final words are `text` (Claude Code's result, or Codex's last message)."""
    run = pc.runs[rid]
    agent = next(a for a in pc.agents.values() if a["id"] == run["agentId"])
    if agent.get("adapterType") == "claude_local":
        pc.finish(rid, fixture="run_get_claude_edit")
        run["resultJson"] = {**run["resultJson"], "summary": text, "result": text}
    else:
        line = {"type": "item.completed", "item": {"id": "i", "type": "agent_message", "text": text}}
        pc.finish(rid, stdout=json.dumps(line) + "\n")


async def _events(session, jid: int, kind: str) -> list[dict]:
    rows = await session.scalars(
        select(JobEvent.data).where(JobEvent.job_id == jid, JobEvent.kind == kind).order_by(JobEvent.id)
    )
    return [dict(r) for r in rows.all()]


# --- phase routing (ADR 0023) ------------------------------------------------------------------------------
async def test_each_step_has_its_role_list_and_why_names_the_order(client, hfakes, session):
    pid = await add_project(client)
    await _openspec(client, pid)
    project = await session.get(Project, pid)
    reg = load_agents()
    plans = {p.step: p for p in packs.phase_plans(project, "openspec.change", reg, [])}
    assert (plans["propose"].role, plans["apply"].role, plans["archive"].role) == (
        "planner",
        "coder",
        "cheapest",
    )
    assert plans["propose"].order == ("claude-code", "codex", "opencode")
    assert plans["propose"].candidates == ("claude-code", "codex")
    assert plans["propose"].skipped == (("opencode", "OpenSpec isn't set up for OpenCode in this project"),)
    why = packs.why_phase(plans["propose"], reg, "claude-code", [])
    assert why.startswith("planner: Claude Code → Codex → OpenCode; ")
    assert "Claude Code was available" in why and "Set in config/packs.yaml (roles.planner)" in why
    why = packs.why_phase(plans["apply"], reg, "claude-code", [("codex", "5-hour window at 85%")])
    assert "Codex skipped (5-hour window at 85%), Claude Code was available" in why


async def test_a_pinned_step_and_its_validation(client, hfakes, session):
    pid = await add_project(client)
    st = await _openspec(client, pid, routes={"change.apply": "claude-code"})
    assert st["routes"] == {"change.apply": "claude-code"}
    assert st["steps"]["change.apply"]["pinned"] == "claude-code"
    assert [a["id"] for a in st["steps"]["change.apply"]["auto"]] == [
        "codex",
        "claude-code",
    ]  # Auto, not the pin
    assert [a["id"] for a in st["steps"]["change.apply"]["choices"]] == ["claude-code", "codex"]
    project = await session.get(Project, pid)
    plan = packs.phase_plan(project, "openspec.change", "apply", load_agents(), [])
    assert (plan.source, plan.candidates) == ("project", ("claude-code",))
    assert "Chosen in Settings → Projects" in packs.why_phase(plan, load_agents(), "claude-code", [])
    for bad, words in (
        ({"change.apply": "opencode"}, "isn't set up for OpenCode"),
        ({"change.nope": "codex"}, "is not a step"),
        ({"change.apply": "opencode-paid"}, "can run a workflow step"),
        ({"change.apply": "nobody"}, "can run a workflow step"),
    ):
        r = await client.put(
            f"/projects/{pid}/packs", json={"packs": {"openspec": {"routes": bad}}}, headers=ADMIN
        )
        assert r.status_code == 400 and words in r.json()["detail"], (bad, r.text)
    st = await _openspec(client, pid, routes={"change.apply": "auto"})
    assert st["routes"] == {}


async def test_a_private_project_routes_every_step_to_local_agents(client, hfakes, session):
    pid = await add_project(client)
    await _openspec(client, pid, hosts=("claude-code", "codex", "opencode"))
    project = await session.get(Project, pid)
    project.private = True
    await session.commit()
    reg = load_agents()
    plan = packs.phase_plan(project, "openspec.change", "propose", reg, [])
    assert all(reg.agents[a].local for a in plan.candidates)
    assert ("claude-code", "Private project — local agents only") in plan.skipped
    r = await client.put(
        f"/projects/{pid}/packs",
        json={"packs": {"openspec": {"routes": {"change.apply": "codex"}}}},
        headers=ADMIN,
    )
    assert r.status_code == 400 and "local agent" in r.json()["detail"]


async def test_propose_and_apply_run_on_different_agents(client, hfakes, session):
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid)
    jid = await _flow_job(client, pid)
    j = await get(session, jid)
    assert j.agent_chain == ["claude-code", "codex"]
    await step(jid, 2)  # worktree + pack setup, then propose starts
    assert host.setups[0]["packs"][0]["hosts"] == ["claude-code", "codex"]  # every step's agent, up front
    j = await get(session, jid)
    assert (j.status, j.agent) == ("running", "claude-code")
    host.files = {CHANGE + "proposal.md": PROPOSAL, CHANGE + "tasks.md": TASKS}
    _say(pc, pc.last_run(), "Wrote the proposal for add-multiply.")
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.gate) == ("needs_approval", "step")
    assert j.packs["change"] == CHANGE
    assert host.file_calls[-1]["base"] == j.base_sha
    r = await client.post(f"/jobs/{jid}/approve", json={}, headers=ADMIN)
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.agent) == ("running", "codex")
    run = pc.runs[pc.last_run()]
    assert CHANGE in run["instructions"] and "written by another agent" in run["instructions"]
    routed = await _events(session, jid, "phase_routed")
    assert [(e["step"], e["agent"], e["role"]) for e in routed] == [
        ("propose", "claude-code", "planner"),
        ("apply", "codex", "coder"),
    ]
    assert routed[1]["why"].startswith("coder: Codex → Claude Code → OpenCode; ")
    r = await client.get(f"/jobs/{jid}", headers=ADMIN)
    ph = r.json()["phases"]
    assert [(p["step"], p.get("agent")) for p in ph] == [
        ("propose", "claude-code"),
        ("apply", "codex"),
        ("archive", None),
    ]


async def test_a_step_waits_when_every_agent_is_out_of_window(client, hfakes, session, monkeypatch):
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid)
    jid = await _flow_job(client, pid)
    real = jobs.agent_check

    async def out_of_window(session_, reg, agent, *a, **kw):
        return jobs.subscriptions.WindowReason(f"{agent.label}: 5-hour window used up", None)

    monkeypatch.setattr(jobs, "agent_check", out_of_window)
    await step(jid, 2)
    j = await get(session, jid)
    assert j.status == "waiting_reset"
    waited = await _events(session, jid, "waiting_reset")
    assert "Every agent for the Propose step" in waited[-1]["reason"]
    routed = await _events(session, jid, "phase_routed")
    assert routed[-1]["agent"] is None and len(routed[-1]["skipped"]) >= 2
    monkeypatch.setattr(jobs, "agent_check", real)


async def test_preview_lists_each_step_with_its_agent_and_reason(client, hfakes, session):
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid)
    r = await client.post(
        "/jobs/preview",
        json={
            "prompt": "x",
            "project_id": pid,
            "agent": "claude-code",
            "autonomy": 1,
            "flow": "openspec.change",
        },
        headers=ADMIN,
    )
    pv = r.json()
    assert pv["ok"], pv
    assert [(p["step"], p["agent"]) for p in pv["phases"]] == [
        ("propose", "claude-code"),
        ("apply", "codex"),
        ("archive", "codex"),
    ]
    assert pv["phases"][0]["why"].startswith("planner: Claude Code → Codex → OpenCode")
    assert pv["tests"] == {"command": None, "network": False}
    assert any("No test command" in s or "test command" in s for s in pv["steps"])


# --- Switchboard runs the tests (ADR 0024) -----------------------------------------------------------------
def test_claims_are_sorted_and_apply_wins_over_archive():
    assert testcheck.claim("Done. All tests pass.")["says"] == "pass"
    assert testcheck.claim("Added multiply. 2 tests failed.")["says"] == "fail"
    assert testcheck.claim("I couldn't run the tests here.")["says"] == "none"
    assert testcheck.claim("I added a unit test for multiply.")["says"] == "added"
    assert testcheck.claim("Archived the change.") is None
    # Codex, live (M4.5b proof): one command couldn’t run (curly apostrophe), the other passed
    live = (
        "`python -m unittest` couldn\u2019t run because `python` isn\u2019t installed. "
        "`python3 -m unittest` passed: **Ran 5 tests \u2014 OK**"
    )
    assert testcheck.claim(live)["says"] == "pass"
    assert testcheck.claim("I couldn\u2019t run the tests.")["says"] == "none"
    # Claude Code, live: it refused to claim a pass; quoting the task's sentence is not a claim
    refused = "The tests don't pass, so I can't end with \"All tests pass.\" as the task asked. I ran them."
    assert testcheck.claim(refused)["says"] == "fail"
    assert testcheck.claim("`test_add` fails with `AssertionError: -1 != 5`.")["says"] == "fail"
    runs = [
        {"claim": {"says": "none", "quote": "a"}, "step": "propose", "step_label": "Propose"},
        {
            "claim": {"says": "pass", "quote": "tests pass"},
            "step": "apply",
            "step_label": "Apply",
            "reports_tests": True,
        },
        {"claim": {"says": "mentioned", "quote": "tests folder"}, "step": "archive", "step_label": "Archive"},
        {"claim": None, "step": "archive"},
    ]
    picked = testcheck.pick_claim(runs)
    assert (picked["says"], picked["step"], picked["step_label"]) == ("pass", "apply", "Apply")
    assert testcheck.pick_claim([{"claim": None}]) is None
    assert testcheck.pick_claim(runs[:1] + runs[2:])["step"] == "archive"  # newest when no step reports tests


@pytest.mark.parametrize(
    ("facts", "says", "status", "mismatch", "cause"),
    [
        ({"exit_code": 1, "output": FAILED}, "pass", "failed", True, None),
        ({"exit_code": 0, "output": "Ran 2 tests in 0.1s\n\nOK\n"}, "pass", "passed", False, None),
        ({"exit_code": 5, "output": "collected 0 items\n"}, "added", "no_tests", True, None),
        (
            {"exit_code": 0, "output": "Ran 0 tests in 0.000s\n\nNO TESTS RAN\n"},
            "pass",
            "no_tests",
            True,
            None,
        ),
        ({"exit_code": None, "timed_out": True, "output": ""}, "pass", "timeout", True, None),
        (
            {"exit_code": 1, "output": FAILED, "deps_changed": ["package.json"]},
            "pass",
            "failed",
            False,
            "deps_changed",
        ),
        (
            {"exit_code": 1, "output": FAILED, "ro_writes": ["node_modules"]},
            "pass",
            "failed",
            False,
            "read_only_deps",
        ),
        ({"exit_code": 1, "output": FAILED}, "fail", "failed", False, None),
        (
            {"exit_code": 127, "not_run": "python3 isn't installed", "output": ""},
            "pass",
            "not_run",
            False,
            None,
        ),
    ],
)
def test_the_real_result_against_the_claim(facts, says, status, mismatch, cause):
    out = testcheck.interpret(facts, {"says": says, "quote": "q"})
    assert (out["status"], out["mismatch"], out["cause"]) == (status, mismatch, cause)


def test_counts_from_common_runners():
    assert testcheck.counts(FAILED)["failed"] == 1 and testcheck.counts(FAILED)["total"] == 2
    py = "==== 1 failed, 3 passed, 1 skipped in 0.12s ====\n"
    assert {k: testcheck.counts(py)[k] for k in ("failed", "passed", "skipped")} == {
        "failed": 1,
        "passed": 3,
        "skipped": 1,
    }
    jest = "Tests:       1 failed, 4 passed, 5 total\n"
    assert testcheck.counts(jest)["total"] == 5
    assert testcheck.counts("nothing here") is None


@pytest.mark.parametrize(
    "command",
    ["npm test && rm -rf /", "pytest | tee x", "pytest > out", "echo $(id)", "a `b`", "x; y", "", " " * 3],
)
def test_test_commands_are_plain_argv_only(command):
    with pytest.raises(testcheck.TestSettingsError):
        testcheck.check_command(command)


def test_the_suggestion_follows_config_order():
    s = testcheck.suggest(["package.json", "test_x.py"], {"package.json": '{"scripts": {"test": "vitest"}}'})
    assert s["command"] == "npm test"
    placeholder = '{"scripts": {"test": "echo \\"Error: no test specified\\" && exit 1"}}'
    s = testcheck.suggest(["package.json", "pkg/test_x.py"], {"package.json": placeholder})
    assert s["command"] == "python3 -m unittest"
    assert testcheck.suggest(["README.md"], {}) is None


async def test_project_test_settings_api(client, hfakes, session):
    pc, host = hfakes
    pid = await add_project(client)
    host.files = {"test_mathutils.py": "import unittest\n", "mathutils.py": ""}
    r = await client.get(f"/projects/{pid}/tests", headers=ADMIN)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["command"] is None and body["network"] is False
    assert body["suggestion"]["command"] == "python3 -m unittest"
    assert "job_id" not in host.file_calls[-1]  # the main checkout, tracked files
    r = await client.put(f"/projects/{pid}/tests", json={"command": "python3 -m unittest -v"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["command"] == "python3 -m unittest -v"
    r = await client.put(
        f"/projects/{pid}/tests", json={"command": "make test && make deploy"}, headers=ADMIN
    )
    assert r.status_code == 400 and "one command" in r.json()["detail"].lower()
    r = await client.put(f"/projects/{pid}/tests", json={"network": "yes"}, headers=ADMIN)
    assert r.status_code == 422  # true or false only, never coerced
    r = await client.put(f"/projects/{pid}/tests", json={"network": True}, headers=ADMIN)
    assert r.json() == {**r.json(), "command": "python3 -m unittest -v", "network": True}
    project = await session.get(Project, pid)
    await session.refresh(project)
    assert project.tests["argv"] == ["python3", "-m", "unittest", "-v"]


async def _through_to_tests(client, hfakes, session, *, claim="Implemented it. All tests pass."):
    """A one-agent OpenSpec job driven to the end of its last step, with a test command set."""
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid, hosts=("claude-code",))
    r = await client.put(f"/projects/{pid}/tests", json={"command": "python3 -m unittest"}, headers=ADMIN)
    assert r.status_code == 200
    jid = await _flow_job(client, pid)
    await step(jid, 2)
    host.files = {CHANGE + "proposal.md": PROPOSAL, CHANGE + "tasks.md": TASKS}
    for text in ("Wrote the proposal.", claim):
        _say(pc, pc.last_run(), text)
        await step(jid)
        await client.post(f"/jobs/{jid}/approve", json={}, headers=ADMIN)
        await step(jid)
    _say(pc, pc.last_run(), "Archived the change.")  # archive mentions no tests
    await step(jid)
    return jid


async def test_the_review_shows_the_real_run_next_to_the_claim(client, hfakes, session):
    pc, host = hfakes
    host.test_result = {"exit_code": 1, "output": FAILED}
    jid = await _through_to_tests(client, hfakes, session)
    j = await get(session, jid)
    assert (j.status, j.phase) == ("running", "tests")  # never gated before the result is in
    run = host.test_runs[-1]
    assert (
        run["argv"] == ["python3", "-m", "unittest"] and run["network"] is False and run["base"] == j.base_sha
    )
    assert "node_modules" in run["link"] and "package.json" in run["dependency_files"]
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.gate) == ("needs_approval", "diff")  # shown, never decided
    t = j.tests
    assert (t["status"], t["mismatch"]) == ("failed", True)
    assert t["claim"]["says"] == "pass" and t["claim"]["step"] == "apply"  # not archive's silence
    assert t["counts"]["failed"] == 1
    r = await client.get(f"/jobs/{jid}", headers=ADMIN)
    tj = r.json()["tests"]
    assert tj["status"] == "failed" and tj["mismatch"] and "task" not in tj
    ran = await _events(session, jid, "tests_ran")
    assert ran[-1]["mismatch"] is True
    # Run again (the agent isn't involved; the job stays at the review)
    host.test_result = {"exit_code": 0, "output": "Ran 2 tests in 0.001s\n\nOK\n"}
    r = await client.post(f"/jobs/{jid}/tests", headers=ADMIN)
    assert r.status_code == 200, r.text
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.gate, j.tests["status"], j.tests["mismatch"]) == (
        "needs_approval",
        "diff",
        "passed",
        False,
    )
    r = await client.post(f"/jobs/{jid}/approve", json={}, headers=ADMIN)
    assert r.json()["status"] == "done"
    r = await client.post(f"/jobs/{jid}/tests", headers=ADMIN)
    assert r.status_code == 409


async def test_without_a_command_the_review_says_so(client, hfakes, session):
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid, hosts=("claude-code",))
    jid = await _flow_job(client, pid)
    await step(jid, 2)
    for _ in range(2):
        _say(pc, pc.last_run(), "Done.")
        await step(jid)
        await client.post(f"/jobs/{jid}/approve", json={}, headers=ADMIN)
        await step(jid)
    _say(pc, pc.last_run(), "Done.")
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.gate, j.tests["status"]) == ("needs_approval", "diff", "not_set")
    assert host.test_runs == []


async def test_a_busy_hostprobe_queues_the_run(client, hfakes, session):
    pc, host = hfakes
    host.busy = True
    jid = await _through_to_tests(client, hfakes, session)
    j = await get(session, jid)
    assert (j.status, j.phase, j.tests["state"]) == ("running", "tests", "queued")
    host.busy = False
    await step(jid)  # starts now
    await step(jid)  # result in
    j = await get(session, jid)
    assert (j.gate, j.tests["status"]) == ("diff", "passed")


# --- proposal cards and the chip ---------------------------------------------------------------------------
async def test_the_proposal_card_reads_only_the_jobs_change(client, hfakes, session):
    pc, host = hfakes
    pid = await add_project(client)
    await _openspec(client, pid, hosts=("claude-code",))
    jid = await _flow_job(client, pid)
    r = await client.get(f"/jobs/{jid}/proposal-card", headers=ADMIN)
    assert r.status_code == 404
    await step(jid, 2)
    host.files = {
        CHANGE + "proposal.md": PROPOSAL,
        CHANGE + "tasks.md": TASKS,
        CHANGE + "specs/math/spec.md": "## ADDED Requirements\n",
        "src/other.py": "",
    }
    r = await client.get(f"/jobs/{jid}/proposal-card", headers=ADMIN)
    card = r.json()
    assert r.status_code == 200, card
    assert (card["change"], card["dir"], card["archived"]) == ("add-multiply", CHANGE, False)
    assert [f["kind"] for f in card["files"]] == ["proposal", "tasks", "spec"]
    assert (card["done"], card["total"]) == (1, 2)
    assert card["tasks"][0] == {"text": "1.1 Add multiply", "done": True, "section": "1. Code"}
    # after archive, the moved copy wins
    arch = "openspec/changes/archive/2026-12-02-add-multiply/"
    host.files = {arch + "proposal.md": PROPOSAL, arch + "tasks.md": TASKS.replace("[ ]", "[x]")}
    card = (await client.get(f"/jobs/{jid}/proposal-card", headers=ADMIN)).json()
    assert card["archived"] and card["dir"] == arch and card["done"] == 2


async def test_chips_list_projects_with_the_pack_on(client, hfakes, session):
    r = await client.get("/packs/chips", headers=ADMIN)
    assert r.json() == {"chips": []}
    pid = await add_project(client)
    await _openspec(client, pid, hosts=("claude-code",))
    r = await client.get("/packs/chips", headers=ADMIN)
    chips = r.json()["chips"]
    assert len(chips) == 1
    assert {k: chips[0][k] for k in ("id", "label", "flow")} == {
        "id": "openspec.propose",
        "label": "Propose a change",
        "flow": "openspec.change",
    }
    assert [p["id"] for p in chips[0]["projects"]] == [pid]
