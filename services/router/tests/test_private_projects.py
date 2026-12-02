"""Private projects (M4.5a-2, ADR 0020): everything for the project stays on this machine.

The rule is enforced in the router, not in the UI, so these tests drive the real job paths: preview,
create, every run launch (next level, flow step, resume after a usage reset), reroute, paid overflow and
pack flows. A local agent is injected through the fleet overlay (the `opencode-local` entry itself lands
with the agent, M4.5a-2 step 2), so the enforcement is tested whether or not a local agent is configured.
"""

import pytest
import yaml

from app import agents as agents_mod
from app import jobs
from app.agents import AgentsConfigError, load_agents, parse
from app.models import Job, Project
from tests.conftest import ADMIN
from tests.test_jobs import REPO, FakeHost, FakePaperclip, add_project, get, start, step  # noqa: F401


@pytest.fixture
def fakes(mock_http, litellm):
    pc, host = FakePaperclip(), FakeHost()
    pc.install(mock_http)
    host.install(mock_http)
    return pc, host


def with_local_agent(monkeypatch, agent_id: str = "opencode-local") -> str:
    """Add a `local: true` agent to the loaded registry the way agents.yaml will once the spike is in."""
    raw = yaml.safe_load((agents_mod.get_settings().config_dir / "agents.yaml").read_text())
    paid = raw["agents"]["opencode-paid"]
    raw["agents"][agent_id] = {
        **{k: v for k, v in paid.items() if k != "paid"},
        "label": "OpenCode (local model)",
        "local": True,
        "model": "local-code",
        "models": ["local-code"],
        "cost": "none",
    }
    base = parse(raw)
    monkeypatch.setattr(agents_mod, "load_base", lambda config_dir=None: base)
    agents_mod._merged = None
    return agent_id


async def set_private(client, pid: int, value: bool = True, confirm: bool = False):
    return await client.put(
        f"/projects/{pid}/private", json={"private": value, "confirm": confirm}, headers=ADMIN
    )


# --- the config promise ---------------------------------------------------------------------------
def test_local_true_is_refused_unless_the_model_is_a_local_only_alias():
    raw = yaml.safe_load((agents_mod.get_settings().config_dir / "agents.yaml").read_text())
    base = {
        **{k: v for k, v in raw["agents"]["opencode-paid"].items() if k != "paid"},
        "local": True,
        "models": ["local-code"],
    }

    def reg(model, **over):
        d = {**raw, "agents": {**raw["agents"], "a-local": {**base, "model": model, **over}}}
        return parse(d)

    assert reg("local-code").agents["a-local"].local  # the real thing loads

    for model, msg in [
        ("fast", "is served by cerebras, groq, which is not local"),  # a cloud alias
        ("locla-code", "is not an alias"),  # a typo
        ("ollama/qwen3:4b", "names a deployment directly"),  # bypasses the profile
        (None, "needs `model` set to a local LiteLLM alias"),
    ]:
        with pytest.raises(AgentsConfigError, match=msg):
            reg(model)

    with pytest.raises(AgentsConfigError, match="either local or paid"):
        reg("local-code", paid=True)


def test_a_local_alias_may_not_have_litellm_fallbacks(tmp_path, monkeypatch):
    """`local` falling back to a cloud alias would send a private project's code out of the machine."""
    cfg = agents_mod.get_settings().config_dir
    for name in ("providers.yaml", "agents.yaml", "local-models.yaml", "litellm.yaml"):
        (tmp_path / name).write_text((cfg / name).read_text())
    raw = yaml.safe_load((tmp_path / "litellm.yaml").read_text())
    raw["router_settings"]["fallbacks"].append({"local-code": ["fast"]})
    (tmp_path / "litellm.yaml").write_text(yaml.safe_dump(raw))
    monkeypatch.setattr(agents_mod.get_settings(), "config_dir", tmp_path)
    assert "must have no fallbacks" in (agents_mod._not_local_only("local-code") or "")


def test_the_overlay_cannot_give_a_local_agent_a_cloud_model(monkeypatch):
    aid = with_local_agent(monkeypatch)
    agents_mod.set_overlay([{"id": aid, "builtin": True, "model": "fast"}])
    try:
        assert load_agents().agents[aid].model == "local-code"  # the cloud model is dropped
    finally:
        agents_mod.set_overlay([])


# --- the job paths --------------------------------------------------------------------------------
async def test_preview_and_create_refuse_a_cloud_agent(client, fakes, session, monkeypatch):
    aid = with_local_agent(monkeypatch)
    pid = await add_project(client)
    assert (await set_private(client, pid)).status_code == 200

    r = await client.post(
        "/jobs/preview",
        json={"prompt": "Add multiply", "project_id": pid, "agent": "claude-code", "autonomy": 1},
        headers=ADMIN,
    )
    assert r.status_code == 200 and not r.json()["ok"]
    assert "Private project — choose a local agent" in r.json()["problem"]
    assert r.json()["agents"][0]["reason"] == "Private project — choose a local agent"

    r = await client.post(
        "/jobs",
        json={"prompt": "Add multiply", "project_id": pid, "agent": "claude-code", "autonomy": 1},
        headers=ADMIN,
    )
    assert r.status_code == 409 and "choose a local agent" in r.json()["detail"]

    # the local agent is fine, and its request row is marked private
    r = await client.post(
        "/jobs",
        json={"prompt": "Add multiply", "project_id": pid, "agent": aid, "autonomy": 1},
        headers=ADMIN,
    )
    assert r.status_code == 201, r.text
    job = await session.get(Job, r.json()["id"])
    from app.models import Request as RequestRow

    assert (await session.get(RequestRow, job.request_id)).private is True


async def test_a_cloud_fallback_later_in_the_chain_is_refused_too(client, fakes, monkeypatch):
    aid = with_local_agent(monkeypatch)
    pid = await add_project(client)
    await set_private(client, pid)
    r = await client.post(
        "/jobs",
        json={"prompt": "Add multiply", "project_id": pid, "agents": [aid, "codex"], "autonomy": 1},
        headers=ADMIN,
    )
    assert r.status_code == 409 and "choose a local agent" in r.json()["detail"]


async def test_with_no_local_agent_the_reason_says_where_to_go(client, fakes, monkeypatch):
    """A fleet with no local agent at all (an older agents.yaml, or the owner removed it)."""
    raw = yaml.safe_load((agents_mod.get_settings().config_dir / "agents.yaml").read_text())
    raw["agents"] = {k: v for k, v in raw["agents"].items() if not v.get("local")}
    base = parse(raw)
    monkeypatch.setattr(agents_mod, "load_base", lambda config_dir=None: base)
    agents_mod._merged = None

    pid = await add_project(client)
    await set_private(client, pid)
    r = await client.post(
        "/jobs/preview",
        json={"prompt": "Add multiply", "project_id": pid, "agent": "claude-code", "autonomy": 1},
        headers=ADMIN,
    )
    assert r.status_code == 200 and jobs.NO_LOCAL_AGENT in r.json()["problem"]
    assert "Settings → Local models" in jobs.NO_LOCAL_AGENT


async def test_the_shipped_local_agent_is_the_one_a_private_project_may_use(client, fakes, session):
    """config/agents.yaml ships `opencode-local`; it is local, never paid, and not in any chain."""
    reg = load_agents()
    local = [a for a in reg.agents.values() if a.local]
    assert [a.id for a in local] == ["opencode-local"]
    a = local[0]
    assert a.model == "local-agent" and a.models == ("local-agent",) and not a.paid
    assert a.weak and "weak agents" in a.weak  # the UI has to say so
    project = Project(id=1, name="p", path=REPO, slug="p", private=True)
    assert jobs.private_block(reg, a, project) is None
    why = jobs.private_block(reg, reg.agents["claude-code"], project)
    assert why == "Private project — choose a local agent"


async def test_the_local_agent_is_capped_at_the_profiles_autonomy(client, fakes):
    """M4.5a-2: on a 4 GB profile it may plan and edit under review, never run unattended."""
    from app import local_profile

    reg = load_agents()
    a = reg.agents["opencode-local"]
    local_profile.set_active("small")
    assert a.autonomy_cap() == 1
    assert a.level_unavailable(reg.levels[1]) is None
    why = a.level_unavailable(reg.levels[2])
    assert why and "capped at autonomy 1" in why and "Settings → Local models" in why
    local_profile.set_active("medium")
    assert a.autonomy_cap() == 2 and a.level_unavailable(reg.levels[2]) is None
    local_profile.set_active("small")


async def test_a_model_that_fakes_tool_calls_makes_the_agent_unavailable(client, fakes, session):
    """The probe's finding is shown as the reason, not hidden (app/tool_probe.py)."""
    from app import tool_probe

    reg = load_agents()
    project = Project(id=1, name="p", path=REPO, slug="p", private=True)
    await tool_probe.save(
        session,
        {"model": "local-agent", "ok": False, "detail": "answered with text instead: ```json…", "at": "x"},
    )
    clis, bwrap = await jobs.host_facts()
    why = await jobs.agent_check(
        session, reg, reg.agents["opencode-local"], reg.levels[1], project, clis, bwrap
    )
    assert why and "doesn't make real tool calls" in why and "qwen3 instruct family" in why
    # a passing probe gets out of the way
    await tool_probe.save(session, {"model": "local-agent", "ok": True, "detail": "read_file", "at": "x"})
    why = await jobs.agent_check(
        session, reg, reg.agents["opencode-local"], reg.levels[1], project, clis, bwrap
    )
    assert why is None or "not installed" in str(why)  # only the CLI check may stand in the way


async def test_paid_overflow_is_refused_in_a_private_project(client, fakes, session):
    pid = await add_project(client)
    await set_private(client, pid)
    r = await client.post(
        "/jobs/preview",
        json={
            "prompt": "Add multiply",
            "project_id": pid,
            "agent": "claude-code",
            "autonomy": 1,
            "paid_budget_usd": 1.0,
        },
        headers=ADMIN,
    )
    assert r.status_code == 200 and r.json()["problem"] == jobs.PAID_IN_PRIVATE
    r = await client.post(
        "/jobs",
        json={
            "prompt": "Add multiply",
            "project_id": pid,
            "agent": "claude-code",
            "autonomy": 1,
            "paid_budget_usd": 1.0,
        },
        headers=ADMIN,
    )
    assert r.status_code == 409 and r.json()["detail"] == jobs.PAID_IN_PRIVATE


async def test_reroute_to_a_cloud_agent_is_refused(client, fakes, session, monkeypatch):
    """A job waiting on a usage limit can be moved to another agent — but not out of the machine."""
    aid = with_local_agent(monkeypatch)
    job = await start(client, agent="claude-code", autonomy=0)
    jid = job["id"]
    j = await get(session, jid)
    pid = j.project_id
    assert (await set_private(client, pid, confirm=True)).status_code == 200
    # the switch handed the job back; put it where "Run on another agent" is offered
    j = await get(session, jid)
    j.status, j.gate = "waiting_reset", "limit"
    await session.commit()

    r = await client.post(f"/jobs/{jid}/reroute", json={"agent": "codex"}, headers=ADMIN)
    assert r.status_code == 409 and "choose a local agent" in r.json()["detail"]
    assert aid  # the local one is the only acceptable target


async def test_every_run_launch_is_checked_not_only_the_first(client, fakes, session):
    """The project becomes private between two runs of one job: the next level never starts."""
    pc, _ = fakes
    job = await start(client, agent="claude-code", autonomy=1)
    jid = job["id"]
    await step(jid)  # read_only run starts
    pc.finish(pc.last_run(), fixture="run_get_claude_plan")
    await step(jid)
    j = await get(session, jid)
    assert (j.status, j.gate) == ("needs_approval", "plan")
    r = await client.post(f"/jobs/{jid}/approve", json={}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["status"] == "queued"

    # Private goes on while the job sits between its two runs.
    p = await session.get(Project, j.project_id)
    p.private = True
    await session.commit()

    runs_before = len(pc.runs)
    await step(jid)
    j = await get(session, jid)
    assert len(pc.runs) == runs_before, "the edit run must not start in a private project"
    assert j.status == "needs_approval" and j.gate in ("diff", "result")
    events = [e.kind for e in await _events(session, jid)]
    assert "needs_approval" in events


async def test_resume_after_a_usage_reset_is_checked(client, fakes, session):
    pc, _ = fakes
    job = await start(client, agent="claude-code", autonomy=0)
    jid = job["id"]
    j = await get(session, jid)
    j.status, j.gate, j.resume_at = "waiting_reset", None, None
    p = await session.get(Project, j.project_id)
    p.private = True
    await session.commit()
    runs_before = len(pc.runs)
    await step(jid, times=2)
    assert len(pc.runs) == runs_before
    j = await get(session, jid)
    assert j.status in ("needs_approval", "stopped", "waiting_reset") and j.status != "running"


async def _events(session, job_id: int):
    from sqlalchemy import select

    from app.models import JobEvent

    return (await session.scalars(select(JobEvent).where(JobEvent.job_id == job_id))).all()


# --- the switch itself ----------------------------------------------------------------------------
async def test_turning_private_on_lists_the_live_jobs_and_needs_a_confirm(client, fakes, session):
    pc, _ = fakes
    job = await start(client, agent="claude-code", autonomy=1)
    jid = job["id"]
    await step(jid)
    j = await get(session, jid)
    assert j.status == "running"
    pid = j.project_id

    impact = await client.get(f"/projects/{pid}/private-impact", headers=ADMIN)
    assert impact.status_code == 200
    assert [x["id"] for x in impact.json()["jobs"]] == [jid]
    assert impact.json()["jobs"][0]["action"] == "stopped"

    r = await set_private(client, pid, confirm=False)
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["code"] == "private_affects_jobs" and [x["id"] for x in d["jobs"]] == [jid]
    assert (await session.get(Project, pid)).private is False  # nothing changed yet

    r = await set_private(client, pid, confirm=True)
    assert r.status_code == 200 and r.json()["private"] is True and r.json()["stopped"] == [jid]
    j = await get(session, jid)
    assert j.status == "stopped" and "private" in (j.error or "")
    assert jid in pc.cancelled or j.status == "stopped"


async def test_a_waiting_job_is_handed_back_not_stopped(client, fakes, session):
    job = await start(client, agent="claude-code", autonomy=1)
    jid = job["id"]
    j = await get(session, jid)
    j.status, j.gate = "waiting_reset", "limit"
    await session.commit()
    r = await set_private(client, j.project_id, confirm=True)
    assert r.status_code == 200 and r.json()["handed_back"] == [jid]
    j = await get(session, jid)
    assert j.status == "needs_approval" and j.resume_at is None


async def test_turning_private_off_leaves_the_jobs_alone(client, fakes, session):
    pid = await add_project(client)
    assert (await set_private(client, pid)).status_code == 200
    r = await set_private(client, pid, value=False)
    assert r.status_code == 200 and r.json()["private"] is False and r.json()["stopped"] == []
    # and the same switch twice is not an error
    assert (await set_private(client, pid, value=False)).status_code == 200


async def test_a_private_project_with_no_live_jobs_needs_no_confirm(client, fakes, session):
    pid = await add_project(client)
    r = await set_private(client, pid, confirm=False)
    assert r.status_code == 200 and r.json()["private"] is True
    assert (await client.get("/projects", headers=ADMIN)).json()["projects"][0]["private"] is True


# --- pack flows -----------------------------------------------------------------------------------
async def test_a_pack_flow_step_needs_a_local_agent(session, monkeypatch):
    from app.packs import service as packs

    with_local_agent(monkeypatch)
    reg = load_agents()
    project = Project(id=1, name="p", path=REPO, slug="p", private=True)
    project.packs = {"openspec": {"enabled": True, "hosts": ["claude-code", "opencode"]}}
    why = packs.check_flow("openspec.change", project, reg.agents["claude-code"], 1)
    assert why == "Private project — choose a local agent"
    project.private = False
    assert packs.check_flow("openspec.change", project, reg.agents["claude-code"], 1) is None


# --- the quota guard never leaves the machine -----------------------------------------------------
def test_no_local_alias_has_a_cloud_stand_in_or_a_fallback():
    """The quota guard swaps a busy alias for an `equivalent:` one; a local alias must have none, and
    config/litellm.yaml must not make a local alias fall back either."""
    from app.registry import load_registry

    reg = load_registry()
    from app.local_profile import LOCAL_ALIASES

    for alias in LOCAL_ALIASES:
        assert not reg.equivalent.get(alias), f"{alias} has stand-ins"
        assert not agents_mod._alias_fallbacks(alias), f"{alias} falls back"
        for d in reg.alias(alias):
            assert reg.providers[d.provider].privacy == "local"


async def test_a_job_already_waiting_for_you_is_not_listed_again(client, fakes, session):
    """The switch lists what would run on its own. A job at a gate cannot, and `agent_check` refuses it
    at its next launch — listing it would "end" something already stopped, every time (M4.5a-2)."""
    job = await start(client, agent="claude-code", autonomy=1)
    jid = job["id"]
    j = await get(session, jid)
    pid = j.project_id
    j.status, j.gate = "needs_approval", "plan"
    await session.commit()

    impact = await client.get(f"/projects/{pid}/private-impact", headers=ADMIN)
    assert impact.status_code == 200 and impact.json()["jobs"] == []
    # so the switch goes on without a question
    r = await set_private(client, pid, confirm=False)
    assert r.status_code == 200 and r.json()["private"] is True
    # and the job is still yours to review, untouched
    j = await get(session, jid)
    assert (j.status, j.gate) == ("needs_approval", "plan")
    # approving it would start the next run, and that run is refused
    reg = load_agents()
    project = await session.get(Project, pid)
    clis, bwrap = await jobs.host_facts()
    why = await jobs.agent_check(session, reg, reg.agents["claude-code"], reg.levels[1], project, clis, bwrap)
    assert why == "Private project — choose a local agent"


# --- M4.5a-3: the launcher sandbox (ADR 0022) -----------------------------------------------------
@pytest.fixture
def kfakes(mock_http, litellm):
    """Paperclip + hostprobe + LiteLLM's /key routes: a local run mints its own key."""
    from tests.test_m65 import FakeKeys

    pc, host, keys = FakePaperclip(), FakeHost(), FakeKeys()
    pc.install(mock_http)
    host.install(mock_http)
    keys.install(mock_http)
    return pc, host


async def _local_job(client, session, autonomy: int = 1) -> tuple[int, int]:
    from app import tool_probe

    await tool_probe.save(session, {"model": "local-agent", "ok": True, "detail": "read_file", "at": "x"})
    pid = await add_project(client)
    assert (await set_private(client, pid, confirm=True)).status_code == 200
    r = await client.post(
        "/jobs",
        json={"prompt": "Add multiply", "project_id": pid, "agent": "opencode-local", "autonomy": autonomy},
        headers=ADMIN,
    )
    assert r.status_code == 201, r.text
    return pid, r.json()["id"]


def _argv(pc) -> list[str]:
    cfg = pc.runs[pc.last_run()]["config"]
    return [cfg["command"], *cfg["args"]]


async def test_a_private_job_on_the_local_agent_runs_inside_the_sandbox(client, kfakes, session):
    pc, host = kfakes
    _, jid = await _local_job(client, session)
    await step(jid)
    argv = _argv(pc)
    assert argv[:3] == host.sandbox["launcher"] and argv[3] == "run"
    pre = argv[: argv.index("--")]
    assert pre[pre.index("--sandbox") + 1] == "litellm-only"
    assert pre[pre.index("--tool") + 1] == "ripgrep"
    assert argv[argv.index("--") + 1] == "opencode"
    ev = [e for e in await _events(session, jid) if e.kind == "sandbox"]
    assert ev and ev[0].data["enforced"] is True


async def test_where_the_self_test_fails_the_run_says_so_and_is_not_locked_down(client, kfakes, session):
    """Never assumed: /hw's self-test decides, the job records it, and the preview says it in words."""
    pc, host = kfakes
    host.sandbox = {**host.sandbox, "available": False, "reason": "user namespaces are off"}
    pid, jid = await _local_job(client, session)
    r = await client.post(
        "/jobs/preview",
        json={"prompt": "x", "project_id": pid, "agent": "opencode-local", "autonomy": 1},
        headers=ADMIN,
    )
    steps = " ".join(r.json()["steps"])
    assert "Not locked down on this machine (user namespaces are off)" in steps
    await step(jid)
    pre = _argv(pc)[: _argv(pc).index("--")]
    assert pre[pre.index("--sandbox") + 1] == "off" and "--tool" in pre and "--lock-dir" in pre
    ev = [e for e in await _events(session, jid) if e.kind == "sandbox"]
    assert ev and ev[0].data == {"enforced": False, "reason": "user namespaces are off", "run_index": 0}


async def test_the_local_agent_needs_its_ripgrep_tool_pack(client, fakes, session):
    _, host = fakes
    host.ripgrep = False
    reg = load_agents()
    project = Project(id=1, name="p", path=REPO, slug="p", private=True)
    clis, bwrap = await jobs.host_facts()
    from app.packs import service as packs_service

    packs_service.forget_installed()
    why = await jobs.agent_check(
        session, reg, reg.agents["opencode-local"], reg.levels[1], project, clis, bwrap
    )
    assert why and "needs the ripgrep tool pack" in why and "Connections → Workflow packs" in why
    packs_service.forget_installed()


async def test_the_fleet_shows_the_lock_down_in_words(client, fakes):
    r = await client.get("/agents", headers=ADMIN)
    a = next(x for x in r.json()["agents"] if x["id"] == "opencode-local")
    assert a["sandbox"]["enforced"] is True and a["sandbox"]["text"].startswith("Locked down")
    assert "still read your files" in a["sandbox"]["text"]  # what isn't enforced, said too
    assert a["tools_missing"] is None
