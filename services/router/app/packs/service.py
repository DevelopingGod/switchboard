"""Per-project pack settings, what a job sets up, and graphify's holdout (M4.5a, ADRs 0018-0019).

`projects.packs` (JSONB):
    {"openspec": {"enabled": true, "hosts": ["claude-code"], "routes": {"change.apply": "codex"}},
     "graphify": {"mode": "auto" | "always" | "off", "hosts": [...],
                  "measure": {"<agent>|<flow or plain>": {state, round, seen, since, arm, decided, numbers}}}}

`jobs.packs` (JSONB), written when the job's packs are set up:
    {"requested": [...], "setup": {...hostprobe's record, trimmed...}, "refused": [...],
     "graphify": {"group", "round", "used", "control", "reason", "build_ms", "nodes"}}

Packs are lazy (SPEC §8a.6): a job sets up only the pack its workflow uses, plus graphify when the graph
decision says so. Nothing here runs a command: hostprobe does, from the pack's lock.
"""

from __future__ import annotations

import re
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import hostprobe_client
from app.agents import AgentDef
from app.config import get_settings
from app.models import Cost, Job, Project
from app.packs.registry import Pack, Registry, host_of, load

GRAPH_MODES = ("auto", "always", "off")


# --- config/packs.yaml --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Measure:
    holdout_every: int = 5
    min_samples: int = 5
    min_gain: float = 0.10
    recheck_every: int = 20


@dataclass(frozen=True)
class PackConfig:
    min_files: int = 1500
    min_bytes: int = 20_000_000
    measure: Measure = Measure()
    setup_timeout_s: int = 1800
    # M4.5b (ADR 0023): role -> ordered agent ids; "<pack>.<flow>" -> {step id: role}
    roles: dict[str, tuple[str, ...]] = field(default_factory=dict)
    phase_routes: dict[str, dict[str, str]] = field(default_factory=dict)


AGENT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def _routing(raw: dict[str, Any]) -> tuple[dict[str, tuple[str, ...]], dict[str, dict[str, str]]]:
    roles_raw = raw.get("roles") or {}
    if not isinstance(roles_raw, dict):
        raise ValueError("config/packs.yaml roles: a mapping of role -> list of agent ids")
    roles: dict[str, tuple[str, ...]] = {}
    for name, ids in roles_raw.items():
        if not isinstance(name, str) or not AGENT_ID.fullmatch(name):
            raise ValueError(f"config/packs.yaml roles: {name!r} is not a role name (lower-case, dashes)")
        if (
            not isinstance(ids, list)
            or not ids
            or not all(isinstance(i, str) and AGENT_ID.fullmatch(i) for i in ids)
        ):
            raise ValueError(f"config/packs.yaml roles.{name}: a list of agent ids (config/agents.yaml)")
        if len(set(ids)) != len(ids):
            raise ValueError(f"config/packs.yaml roles.{name}: an agent is listed twice")
        roles[name] = tuple(ids)
    routes_raw = raw.get("phase_routes") or {}
    if not isinstance(routes_raw, dict):
        raise ValueError("config/packs.yaml phase_routes: a mapping of <pack>.<flow> -> {step: role}")
    routes: dict[str, dict[str, str]] = {}
    for key, steps in routes_raw.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9-]{1,41}\.[a-z0-9-]{1,20}", key):
            raise ValueError(f"config/packs.yaml phase_routes: {key!r} must be <pack>.<flow>")
        if not isinstance(steps, dict) or not steps:
            raise ValueError(f"config/packs.yaml phase_routes.{key}: a mapping of step id -> role")
        for step, role in steps.items():
            if role not in roles:
                raise ValueError(f"config/packs.yaml phase_routes.{key}.{step}: no role called {role!r}")
        routes[key] = {str(k): str(v) for k, v in steps.items()}
    return roles, routes


_cfg: tuple[float, PackConfig] | None = None


def config() -> PackConfig:
    global _cfg
    path = Path(get_settings().config_dir) / "packs.yaml"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return PackConfig()
    if _cfg and _cfg[0] == mtime:
        return _cfg[1]
    raw = yaml.safe_load(path.read_text()) or {}
    g = raw.get("graphify") or {}
    auto, m = g.get("auto") or {}, g.get("measure") or {}

    def num(d: dict, k: str, default: float, lo: float, hi: float) -> float:
        v = d.get(k, default)
        if not isinstance(v, int | float) or isinstance(v, bool) or not lo <= v <= hi:
            raise ValueError(f"config/packs.yaml graphify {k}: a number from {lo:g} to {hi:g}")
        return v

    cfg = PackConfig(
        min_files=int(num(auto, "min_files", 1500, 1, 10_000_000)),
        min_bytes=int(num(auto, "min_bytes", 20_000_000, 1, 10**12)),
        measure=Measure(
            holdout_every=int(num(m, "holdout_every", 5, 2, 100)),
            min_samples=int(num(m, "min_samples", 5, 1, 100)),
            min_gain=float(num(m, "min_gain", 0.10, 0, 0.9)),
            recheck_every=int(num(m, "recheck_every", 20, 1, 1000)),
        ),
        setup_timeout_s=int(num(raw, "setup_timeout_s", 1800, 60, 7200)),
        **dict(zip(("roles", "phase_routes"), _routing(raw), strict=True)),
    )
    _cfg = (mtime, cfg)
    return cfg


# --- what is installed (hostprobe) ------------------------------------------------------------------------
_installed: tuple[float, dict[str, Any]] | None = None


async def installed(fresh: bool = False) -> dict[str, Any]:
    """hostprobe's view of the store: {"packs": {id: {current, previous, versions}}, "service_path", ...}.
    Cached for 10 s. Never raises: `reachable` False when hostprobe is down."""
    global _installed
    if not fresh and _installed and time.monotonic() - _installed[0] < 10:
        return _installed[1]
    status, data = await hostprobe_client.call("GET", "/packs", timeout=20)
    if status != 200:
        out = {"reachable": False, "error": data.get("error"), "packs": {}}
    else:
        out = {
            "reachable": True,
            "packs": {p["id"]: p for p in data.get("packs") or [] if isinstance(p, dict) and "id" in p},
            "store": data.get("store"),
            "network_isolated": data.get("network_isolated"),
            "service_path": data.get("service_path"),
        }
    _installed = (time.monotonic(), out)
    return out


def forget_installed() -> None:
    global _installed
    _installed = None


# --- per-project settings ---------------------------------------------------------------------------------
def settings_of(project: Project, reg: Registry | None = None) -> dict[str, dict[str, Any]]:
    """A project's pack settings with defaults filled in (every installable pack listed)."""
    reg = reg or load()
    raw = project.packs or {}
    out: dict[str, dict[str, Any]] = {}
    for pack in reg.packs.values():
        if not pack.installable or pack.tool:  # a tool pack has no per-project settings (M4.5a-3)
            continue
        cur = raw.get(pack.id) or {}
        hosts = [h for h in cur.get("hosts") or list(pack.hosts) if h in pack.hosts]
        if pack.auto == "graph":
            mode = cur.get("mode") if cur.get("mode") in GRAPH_MODES else "auto"
            out[pack.id] = {"mode": mode, "hosts": hosts, "measure": cur.get("measure") or {}}
        else:
            out[pack.id] = {"enabled": bool(cur.get("enabled")), "hosts": hosts}
            if pack.flows:  # M4.5b: an agent pinned to a step ("<flow>.<step>": agent id); absent = Auto
                routes = cur.get("routes") or {}
                out[pack.id]["routes"] = {
                    k: v for k, v in routes.items() if isinstance(k, str) and isinstance(v, str)
                }
    return out


class SettingsError(ValueError):
    pass


def update(project: Project, body: dict[str, Any], reg: Registry | None = None) -> dict[str, Any]:
    """Apply `{pack: {enabled?, mode?, hosts?, turn_back_on?}}`; measuring state is kept, or reset by
    `turn_back_on` (a fresh round for every group of that pack)."""
    reg = reg or load()
    cur = settings_of(project, reg)
    if not isinstance(body, dict):
        raise SettingsError("a mapping of pack id -> settings is required")
    for pid, change in body.items():
        pack = reg.get(pid)
        if pack is None or not pack.installable:
            raise SettingsError(f"{pid}: not an installable pack")
        if not isinstance(change, dict):
            raise SettingsError(f"{pid}: a mapping of settings is required")
        entry = dict(cur[pid])
        if "hosts" in change:
            hosts = change["hosts"]
            if not isinstance(hosts, list) or not all(isinstance(h, str) and h in pack.hosts for h in hosts):
                raise SettingsError(f"{pid}: hosts must be among {', '.join(pack.hosts)}")
            entry["hosts"] = list(dict.fromkeys(hosts))
        if pack.auto == "graph":
            if "mode" in change:
                if change["mode"] not in GRAPH_MODES:
                    raise SettingsError(f"{pid}: mode is auto, always or off")
                entry["mode"] = change["mode"]
            if change.get("turn_back_on"):
                entry["measure"] = {}
                if entry["mode"] == "off":
                    entry["mode"] = "auto"
        elif "enabled" in change:
            if not isinstance(change["enabled"], bool):
                raise SettingsError(f"{pid}: enabled is true or false")
            entry["enabled"] = change["enabled"]
        if "routes" in change:
            entry["routes"] = _routes_update(pack, project, entry, change["routes"])
        cur[pid] = entry
    project.packs = cur
    return cur


def _routes_update(pack: Pack, project: Project, entry: dict[str, Any], change: Any) -> dict[str, str]:
    """`{"<flow>.<step>": "auto" | agent id}`: pin an agent to a step for this project, or back to Auto."""
    from app.agents import load_agents  # noqa: PLC0415 - agents import packs' registry at load

    if not isinstance(change, dict) or len(change) > 20:
        raise SettingsError(f"{pack.id}: routes is a mapping of <flow>.<step> -> agent id or auto")
    reg = load_agents()
    routes = dict(entry.get("routes") or {})
    for key, agent_id in change.items():
        fid, _, sid = str(key).partition(".")
        flow = pack.flow(fid)
        if flow is None or not any(st.id == sid for st in flow.steps):
            raise SettingsError(f"{pack.id}: {key} is not a step of one of its workflows")
        if agent_id in (None, "auto"):
            routes.pop(key, None)
            continue
        agent = reg.agents.get(agent_id) if isinstance(agent_id, str) else None
        if agent is None or agent.paid:
            raise SettingsError(f"{pack.id}: no agent called {agent_id!r} can run a workflow step")
        if host_of(agent.cli) not in entry.get("hosts", []):
            raise SettingsError(f"{pack.name} isn't set up for {agent.label} in this project: tick it first")
        if project.private and not agent.local:
            raise SettingsError("Private project — choose a local agent")
        routes[key] = agent.id
    return routes


# --- phase routing (M4.5b, ADR 0023) ------------------------------------------------------------------
@dataclass(frozen=True)
class PhasePlan:
    """Who may run one step, in order, and why that order."""

    step: str
    step_label: str
    role: str | None  # the role from config/packs.yaml, or None when pinned / unrouted
    source: str  # "config" (a role) | "project" (Settings → Projects) | "job" (no route: the job's agents)
    order: tuple[str, ...]  # the full ordered list as configured (for "Why this?")
    candidates: tuple[str, ...]  # what may be tried, in order (order minus agents this project can't use)
    skipped: tuple[tuple[str, str], ...]  # (agent id, why it isn't even tried)


def current_step(job: Job) -> Any | None:
    ref = flow_ref(job.flow)
    if ref is None:
        return None
    steps = ref[1].steps
    return steps[min(job.run_index, len(steps) - 1)]


def phase_plan(
    project: Project, flow_value: str, step_id: str, reg: Any, chain: list[str], *, ignore_pin: bool = False
) -> PhasePlan:
    """The ordered agents for one step of a flow in this project. `chain` is the job's own agents (used when
    the step has no route). Agents the pack isn't set up for here, paid agents and, in a private project,
    cloud agents are listed as skipped with the reason; the rest are tried in order at the step's start."""
    ref = flow_ref(flow_value)
    assert ref is not None
    pack, flow = ref
    step = next(st for st in flow.steps if st.id == step_id)
    st = settings_of(project).get(pack.id) or {}
    pinned = None if ignore_pin else (st.get("routes") or {}).get(f"{flow.id}.{step_id}")
    role = config().phase_routes.get(f"{pack.id}.{flow.id}", {}).get(step_id)
    if pinned:
        source, order = "project", (pinned,)
        role = None
    elif role:
        source, order = "config", config().roles.get(role, ())
    else:
        source, order = "job", tuple(chain)
    if project.private and source != "project":
        # ADR 0020: only local agents, whatever the role says (the role's local agents first, then any other
        # local agent the pack is set up for here).
        extra = tuple(a.id for a in reg.agents.values() if a.local and a.id not in order)
        order = order + extra
    candidates: list[str] = []
    skipped: list[tuple[str, str]] = []
    for aid in order:
        agent = reg.agents.get(aid)
        if agent is None:
            skipped.append((aid, f"{aid} isn't in the fleet (config/packs.yaml roles)"))
        elif agent.paid:
            skipped.append((aid, f"{agent.label} only runs as paid overflow"))
        elif project.private and not agent.local:
            skipped.append((aid, "Private project — local agents only"))
        elif host_of(agent.cli) not in (st.get("hosts") or []):
            skipped.append((aid, f"{pack.name} isn't set up for {agent.label} in this project"))
        elif not agent.runnable:
            skipped.append((aid, agent.note or f"{agent.label} can't run jobs yet"))
        else:
            candidates.append(aid)
    if project.private and source != "project":
        order = tuple(a for a in order if (reg.agents.get(a) is not None and reg.agents[a].local)) or order
    return PhasePlan(step.id, step.label, role, source, tuple(order), tuple(candidates), tuple(skipped))


def phase_plans(project: Project, flow_value: str, reg: Any, chain: list[str]) -> list[PhasePlan]:
    ref = flow_ref(flow_value)
    if ref is None:
        return []
    return [phase_plan(project, flow_value, st.id, reg, chain) for st in ref[1].steps]


def why_phase(plan: PhasePlan, reg: Any, chosen: str | None, tried: list[tuple[str, str]]) -> str:
    """ "planner: Claude Code → Codex → OpenCode; Claude Code was available. Set in config/packs.yaml
    (roles.planner)" — what to reorder, and what happened down the list."""
    names = " → ".join(reg.label(a) for a in plan.order) or "nobody"
    head = (
        f"{plan.role}: {names}"
        if plan.source == "config"
        else f"pinned: {names}"
        if plan.source == "project"
        else f"the job's agents: {names}"
    )
    parts = [f"{reg.label(a)} skipped ({why})" for a, why in [*plan.skipped, *tried]]
    if chosen:
        parts.append(f"{reg.label(chosen)} was available")
    else:
        parts.append("none was available")
    where = {
        "config": f"Set in config/packs.yaml (roles.{plan.role})",
        "project": "Chosen in Settings → Projects",
        "job": "No route for this step: the job's own agents, in order",
    }[plan.source]
    return f"{head}; " + ", ".join(parts) + f". {where}."


# --- the proposal card (M4.5b) ----------------------------------------------------------------------------
def glob_re(pattern: str) -> re.Pattern[str]:
    """Like hostprobe's: `**` crosses folders, `*` and `?` don't; no `/` = a name in any folder."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
            continue
        if pattern.startswith("**", i):
            out, i = out + ".*", i + 2
            continue
        c = pattern[i]
        out += "[^/]*" if c == "*" else "[^/]" if c == "?" else re.escape(c)
        i += 1
    if "/" not in pattern:
        out = "(?:.*/)?" + out
    return re.compile(out + r"\Z")


def glob_match(paths: list[str], patterns: list[str]) -> list[str]:
    res = [glob_re(p) for p in patterns]
    return [p for p in paths if any(r.match(p) for r in res)]


TASK_LINE = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s+(.+?)\s*$")
HEADING = re.compile(r"^#{1,4}\s+(.+?)\s*$")


def parse_tasks(text: str) -> list[dict[str, Any]]:
    """tasks.md -> [{text, done, section}] (GitHub task-list lines under their headings)."""
    out: list[dict[str, Any]] = []
    section = None
    for line in text.splitlines():
        h = HEADING.match(line)
        if h:
            section = h.group(1)
            continue
        m = TASK_LINE.match(line)
        if m and len(out) < 500:
            out.append({"text": m.group(2)[:300], "done": m.group(1) != " ", "section": section})
    return out


def _change_dir(pack: Pack, path: str) -> tuple[str, bool] | None:
    """The change folder a path is in (`openspec/changes/add-x/`), and whether it is the archived copy."""
    assert pack.cards is not None
    for glob, archived in ((pack.cards.archive, True), (pack.cards.dir, False)):
        if not glob:
            continue
        prefix = glob[: -len("*/")]  # "openspec/changes/archive/"
        if path.startswith(prefix):
            name, sep, _ = path[len(prefix) :].partition("/")
            if sep and name and (archived or not (pack.cards.archive or "").startswith(prefix + name + "/")):
                return prefix + name + "/", archived
    return None


async def proposal_card(job: Job, project: Project) -> dict[str, Any] | None:
    """The change this job wrote (proposal, design, tasks, specs), read from its worktree: only files the job
    changed, so other open changes in the project aren't mistaken for it. None if the pack has no cards or
    nothing is there yet."""
    ref = flow_ref(job.flow)
    if ref is None or ref[0].cards is None or not job.base_sha:
        return None
    pack = ref[0]
    cards = pack.cards
    assert cards is not None
    dirs = [d for d in (cards.dir, cards.archive) if d]
    status, res = await hostprobe_client.call(
        "POST",
        "/git/files",
        {
            "project": project.path,
            "slug": project.slug,
            "job_id": job.id,
            "base": job.base_sha,
            "patterns": [d + "**" for d in dirs],
            "read": [d + f for d in dirs for f in cards.files],
        },
    )
    if status != 200:
        return None
    found: dict[str, bool] = {}
    for path in res.get("paths") or []:
        cd = _change_dir(pack, path)
        if cd:
            found[cd[0]] = cd[1]
    if not found:
        return None
    # The archived copy wins (archive moves the folder); otherwise the one with the most files.
    change = sorted(found, key=lambda d: (found[d], sum(p.startswith(d) for p in res.get("paths") or [])))[-1]
    files = [f for f in res.get("files") or [] if f.get("path", "").startswith(change)]

    def kind(path: str) -> str:
        name = path[len(change) :]
        return {"proposal.md": "proposal", "design.md": "design", "tasks.md": "tasks"}.get(name, "spec")

    out_files = [
        {
            "path": f["path"],
            "name": f["path"][len(change) :],
            "kind": kind(f["path"]),
            "text": f["text"],
            "truncated": bool(f.get("truncated")),
        }
        for f in files
    ]
    order = {"proposal": 0, "design": 1, "tasks": 2, "spec": 3}
    out_files.sort(key=lambda f: (order[f["kind"]], f["name"]))
    tasks = next((parse_tasks(f["text"]) for f in out_files if f["kind"] == "tasks"), [])
    name = change.rstrip("/").rsplit("/", 1)[-1]
    return {
        "pack": pack.name,
        "change": name,
        "dir": change,
        "archived": found[change],
        "files": out_files,
        "tasks": tasks,
        "done": sum(t["done"] for t in tasks),
        "total": len(tasks),
    }


# --- flows (OpenSpec) -------------------------------------------------------------------------------------
def flow_ref(value: str | None) -> tuple[Pack, Any] | None:
    """ "openspec.change" -> (pack, flow); None when unknown."""
    if not value or "." not in value:
        return None
    pid, fid = value.split(".", 1)
    pack = load().get(pid)
    flow = pack.flow(fid) if pack else None
    return (pack, flow) if pack and flow else None


def check_flow(value: str | None, project: Project, agent: AgentDef, autonomy: int) -> str | None:
    """None if this job may run the flow, else a plain reason."""
    if not value:
        return None
    ref = flow_ref(value)
    if ref is None:
        return f"Unknown workflow {value}"
    pack, flow = ref
    if not pack.installable:
        return f"{pack.name} can't be used: {pack.refused or pack.lock_problem}"
    st = settings_of(project).get(pack.id) or {}
    if not st.get("enabled"):
        return f"{pack.name} isn't turned on for this project (Settings → Projects)"
    host = host_of(agent.cli)
    if host not in st.get("hosts", []):
        return f"{pack.name} isn't set up for {agent.label} in this project (Settings → Projects)"
    if autonomy < 1:
        return f"{flow.label} writes files, so it needs autonomy 1 or more"
    if project.private and not agent.local:
        # A flow runs one agent per step, so a cloud host would send the project's code out at that step
        # (ADR 0020). The same sentence the job paths use.
        return "Private project — choose a local agent"
    return None


def flow_task(job: Job, agent: AgentDef) -> tuple[str, str] | None:
    """(step label, the task text for the current step) of a flow job."""
    ref = flow_ref(job.flow)
    if ref is None:
        return None
    pack, flow = ref
    step = flow.steps[min(job.run_index, len(flow.steps) - 1)]
    host = host_of(agent.cli)
    invoke = pack.invoke_for(host, step.skill)
    n, total = job.run_index + 1, len(flow.steps)
    change = (job.packs or {}).get("change")
    change_dir = (
        f"`{change}`"
        if change
        else "the change folder this job added under "
        + (f"`{pack.cards.dir.split('*')[0]}`" if pack.cards else "the project")
    )
    task = step.task.replace("{change_dir}", change_dir)
    return step.label, (
        f"{job.prompt}\n\n"
        f"This job follows the {pack.name} workflow ({flow.label}). Step {n} of {total}: {step.label}.\n"
        f"Use the `{step.skill}` skill (invoke it as `{invoke}`)"
        + (
            f"; if it isn't offered to you, read "
            f"`{pack.skill_file.replace('{skill}', step.skill)}` and follow it"
            if pack.skill_file
            else ""
        )
        + f". {task}\n\n"
        "Work only in this folder. Don't commit, don't push. End with a short summary of what you did."
    )


def flow_steps(job: Job) -> int:
    ref = flow_ref(job.flow)
    return len(ref[1].steps) if ref else 0


# --- what a job sets up -----------------------------------------------------------------------------------
def group_key(agent_id: str, flow: str | None) -> str:
    return f"{agent_id}|{flow or 'plain'}"


async def graph_decision(
    session: AsyncSession, project: Project, agent: AgentDef, job: Job, size_fn: Any
) -> dict[str, Any]:
    """Whether this job builds and uses the graph: {eligible, used, control, reason, group, round}.

    Mutates `project.packs` (the group's counters); the caller commits."""
    reg = load()
    pack = next((p for p in reg.packs.values() if p.auto == "graph" and p.installable), None)
    out: dict[str, Any] = {"eligible": False, "used": False, "control": False, "reason": None}
    if pack is None:
        out["reason"] = "no graph pack"
        return out
    st = settings_of(project, reg)[pack.id]
    out["pack"] = pack.id
    host = host_of(agent.cli)
    cfg = config()
    if st["mode"] == "off":
        out["reason"] = "Off for this project"
        return out
    if host not in pack.hosts or host not in st["hosts"]:
        out["reason"] = f"not set up for {agent.label}"
        return out
    inst = (await installed()).get("packs", {}).get(pack.id) or {}
    if not inst.get("current"):
        out["reason"] = f"{pack.name} isn't installed"
        return out
    if st["mode"] == "auto":
        size = await size_fn()
        out["size"] = size
        if size is None:
            out["reason"] = "the project's size is unknown"
            return out
        big = size.get("files", 0) >= cfg.min_files or size.get("bytes", 0) >= cfg.min_bytes
        if not big:
            out["reason"] = (
                f"the project is below the Auto threshold ({size.get('files')} files, "
                f"{round(size.get('bytes', 0) / 1e6, 1)} MB; needs {cfg.min_files} files or "
                f"{round(cfg.min_bytes / 1e6)} MB)"
            )
            return out
    out["eligible"] = True
    key = group_key(job.agent, job.flow)
    out["group"] = key
    measures = dict(st.get("measure") or {})
    m = dict(measures.get(key) or {"state": "measuring", "round": 1, "seen": 0, "since": 0, "arm": "both"})
    m["seen"] = int(m.get("seen", 0)) + 1
    every = cfg.measure.holdout_every
    if m["state"] == "measuring":
        sample = m["seen"] % every == 0
        if m.get("arm", "both") == "both":
            out["used"], out["control"] = not sample, sample
        elif m["arm"] == "control":  # re-check while on: a control every n-th job
            out["used"], out["control"] = not sample, sample
        else:  # re-check while off: the graph every n-th job
            out["used"], out["control"] = sample, not sample
    else:
        m["since"] = int(m.get("since", 0)) + 1
        out["used"] = m["state"] == "on"
        out["control"] = False
        if m["since"] >= cfg.measure.recheck_every:
            m.update(
                state="measuring",
                round=int(m.get("round", 1)) + 1,
                since=0,
                arm="control" if m["state"] == "on" else "graph",
                seen=0,
            )
    out["round"] = m["round"]
    out["reason"] = (
        "control job (runs without the graph to measure it)"
        if out["control"]
        else ("graph used" if out["used"] else "graph off for this group: no token gain")
    )
    measures[key] = m
    project.packs = {**(project.packs or {}), pack.id: {**st, "measure": measures}}
    return out


async def job_requests(
    session: AsyncSession, project: Project, job: Job, agent: AgentDef, worktree_body: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The pack setup requests for this job, and what to record in `jobs.packs`."""
    host = host_of(agent.cli)
    reqs: list[dict[str, Any]] = []
    info: dict[str, Any] = {}
    ref = flow_ref(job.flow)
    hosts = [host]
    if ref is not None:
        # M4.5b: every agent that may take a step later needs the pack's skills for its CLI now (setup runs
        # once, before the first run).
        from app.agents import load_agents  # noqa: PLC0415

        reg = load_agents()
        for aid in job.agent_chain or []:
            a = reg.agents.get(aid)
            if a is not None and host_of(a.cli) in ref[0].hosts and host_of(a.cli) not in hosts:
                hosts.append(host_of(a.cli))
        reqs.append({"id": ref[0].id, "hosts": hosts})

    async def size_fn() -> dict[str, Any] | None:  # only asked when graphify could apply (Auto mode)
        status, res = await hostprobe_client.call("POST", "/git/worktrees/size", worktree_body)
        return res if status == 200 else None

    g = await graph_decision(session, project, agent, job, size_fn)
    info["graphify"] = g
    if g.get("used"):
        gp = load().get(g["pack"])
        ghosts = [h for h in hosts if gp is None or h in gp.hosts] or [host]
        reqs.append({"id": g["pack"], "hosts": ghosts, "graph": True})
    info["requested"] = [r["id"] for r in reqs]
    return reqs, info


def setup_summary(rec: dict[str, Any]) -> dict[str, Any]:
    """What jobs.packs keeps of hostprobe's setup record (the job page shows it)."""
    out: dict[str, Any] = {"refused": rec.get("refused") or [], "bins": rec.get("bins") or [], "packs": {}}
    for pid, p in (rec.get("packs") or {}).items():
        out["packs"][pid] = {
            "name": p.get("name"),
            "version": p.get("version"),
            "verify_ms": p.get("verify_ms"),
            "verify_files": p.get("verify_files"),
            "owned": sorted([*(p.get("owned_dirs") or []), *(p.get("owned_files") or [])])[:200],
            "artifacts": (p.get("artifacts") or [])[:200],
            "edits": [{"path": e.get("path"), "kind": e.get("kind")} for e in p.get("edits") or []][:200],
            "steps": p.get("steps") or [],
            "graph": p.get("graph"),
            "graph_stats": p.get("graph_stats"),
            "cache_used": p.get("cache_used"),
        }
    return out


def agent_note(job: Job) -> str:
    """Told to the agent after its task: what each set-up pack is for."""
    notes = []
    for pid in ((job.packs or {}).get("setup") or {}).get("packs") or {}:
        pack = load().get(pid)
        if pack and pack.note:
            notes.append(pack.note)
    return ("\n\n" + "\n\n".join(notes)) if notes else ""


def allowed_commands(job: Job) -> list[str]:
    out: list[str] = []
    for pid in ((job.packs or {}).get("setup") or {}).get("packs") or {}:
        pack = load().get(pid)
        if pack:
            out += list(pack.allow)
    return out


# --- measuring (ADR 0019) ---------------------------------------------------------------------------------
def tokens_expr():
    """One definition of a job's tokens, shared with Metrics: input + cached input + output."""
    return (
        func.coalesce(Cost.tokens_in, 0)
        + func.coalesce(Cost.tokens_cached, 0)
        + func.coalesce(Cost.tokens_out, 0)
    )


async def samples(session: AsyncSession, project_id: int, group: str) -> list[dict[str, Any]]:
    """Finished jobs of one group with their arm and tokens, newest first (bounded)."""
    agent_id, _, flow = group.partition("|")
    q = (
        select(
            Job.id,
            Job.finished_at,
            Job.packs["graphify"]["used"].astext,
            Job.packs["graphify"]["round"].astext,
            func.coalesce(func.sum(tokens_expr()), 0),
            func.coalesce(func.sum(func.coalesce(Cost.tokens_cached, 0)), 0),
            func.count(Cost.tokens_cached),
        )
        .join(Cost, Cost.job_id == Job.id, isouter=True)
        .where(
            Job.project_id == project_id,
            Job.agent == agent_id,
            Job.status == "done",
            Job.packs["graphify"]["eligible"].astext == "true",
            (Job.flow == flow) if flow != "plain" else Job.flow.is_(None),
        )
        .group_by(Job.id)
        .order_by(Job.finished_at.desc())
        .limit(200)
    )
    rows = (await session.execute(q)).all()
    return [
        {
            "job": r[0],
            "used": r[2] == "true",
            "round": int(r[3] or 0),
            "tokens": int(r[4]),
            "cached": int(r[5]),
            "has_cached": bool(r[6]),
        }
        for r in rows
    ]


def _median(xs: list[int]) -> float | None:
    return float(statistics.median(xs)) if xs else None


async def reconsider(session: AsyncSession, project: Project, group: str) -> dict[str, Any] | None:
    """After a job of the group finished: decide when the round has its samples. Returns the event data of a
    decision (or None). Mutates `project.packs`; the caller commits."""
    reg = load()
    pack = next((p for p in reg.packs.values() if p.auto == "graph"), None)
    if pack is None:
        return None
    st = (project.packs or {}).get(pack.id) or {}
    measures = dict(st.get("measure") or {})
    m = measures.get(group)
    if not m or m.get("state") != "measuring":
        return None
    cfg = config().measure
    rows = await samples(session, project.id, group)
    rnd = int(m.get("round", 1))
    this = [r for r in rows if r["round"] == rnd]
    arm = m.get("arm", "both")
    if arm == "both":
        with_g = [r["tokens"] for r in this if r["used"]][: cfg.min_samples]
        without = [r["tokens"] for r in this if not r["used"]][: cfg.min_samples]
    elif arm == "control":
        without = [r["tokens"] for r in this if not r["used"]][: cfg.min_samples]
        with_g = [r["tokens"] for r in rows if r["used"]][: cfg.min_samples]
    else:
        with_g = [r["tokens"] for r in this if r["used"]][: cfg.min_samples]
        without = [r["tokens"] for r in rows if not r["used"]][: cfg.min_samples]
    if len(with_g) < cfg.min_samples or len(without) < cfg.min_samples:
        return None
    mw, mo = _median(with_g), _median(without)
    gain = (1 - mw / mo) if mo else 0.0
    state = "on" if gain >= cfg.min_gain else "off"
    m = {
        **m,
        "state": state,
        "since": 0,
        "seen": 0,
        "decided": int(time.time()),
        "numbers": {
            "with": mw,
            "without": mo,
            "gain": round(gain, 4),
            "samples": cfg.min_samples,
            "round": rnd,
        },
    }
    measures[group] = m
    project.packs = {**(project.packs or {}), pack.id: {**st, "measure": measures}}
    return {"group": group, "state": state, "gain": round(gain, 4), "with": mw, "without": mo}


def status_line(m: dict[str, Any] | None, counts: tuple[int, int], cfg: Measure | None = None) -> str:
    """The status line: "Measuring (n of 5)", "Saves 23% tokens (rechecks in 12 jobs)" or
    "Off: no gain (rechecks in 12 jobs)"."""
    cfg = cfg or config().measure
    if not m or m.get("state") == "measuring":
        arm = (m or {}).get("arm", "both")
        with_n, without_n = counts
        n = min(with_n, without_n) if arm == "both" else (without_n if arm == "control" else with_n)
        return f"Measuring ({min(n, cfg.min_samples)} of {cfg.min_samples})"
    left = max(0, cfg.recheck_every - int(m.get("since", 0)))
    gain = round(100 * float((m.get("numbers") or {}).get("gain") or 0))
    if m.get("state") == "on":
        return f"Saves {gain}% tokens (rechecks in {left} jobs)"
    return f"Off: no gain (rechecks in {left} jobs)"


async def metrics_rows(session: AsyncSession) -> list[dict[str, Any]]:
    """One row per project + agent + flow that graphify has measured."""
    reg = load()
    pack = next((p for p in reg.packs.values() if p.auto == "graph"), None)
    if pack is None:
        return []
    cfg = config().measure
    projects = (await session.scalars(select(Project).where(Project.removed_at.is_(None)))).all()
    out = []
    for project in projects:
        st = (project.packs or {}).get(pack.id) or {}
        for group, m in sorted((st.get("measure") or {}).items()):
            rows = await samples(session, project.id, group)
            rnd = int(m.get("round", 1))
            this = [r for r in rows if r["round"] == rnd]
            with_rows = [r for r in rows if r["used"]][: cfg.min_samples]
            without_rows = [r for r in rows if not r["used"]][: cfg.min_samples]
            agent_id, _, flow = group.partition("|")
            out.append(
                {
                    "project_id": project.id,
                    "project": project.name,
                    "agent": agent_id,
                    "flow": None if flow == "plain" else flow,
                    "state": m.get("state", "measuring"),
                    "status": status_line(
                        m, (sum(r["used"] for r in this), sum(not r["used"] for r in this)), cfg
                    ),
                    "round": rnd,
                    "median_with": _median([r["tokens"] for r in with_rows]),
                    "median_without": _median([r["tokens"] for r in without_rows]),
                    "cached_with": _median([r["cached"] for r in with_rows]),
                    "cached_without": _median([r["cached"] for r in without_rows]),
                    "samples_with": len([r for r in rows if r["used"]]),
                    "samples_without": len([r for r in rows if not r["used"]]),
                    "cached_known": all(r["has_cached"] for r in [*with_rows, *without_rows])
                    if rows
                    else True,
                    "gain": (m.get("numbers") or {}).get("gain"),
                    "decided": m.get("decided"),
                }
            )
    return out
