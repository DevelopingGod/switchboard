"""Projects: the folders agents may work in (M4a allowlist; SPEC §13.4, ADR 0008).

Adding one asks hostprobe to inspect the folder on the host: it must be the top of a git repository with at
least one commit, and never the Switchboard repository itself. Removing one takes it off the allowlist (its
jobs' history stays). Worktrees and their disk use come from hostprobe; `POST /projects/{id}/cleanup` applies
the retention rule.
"""

from __future__ import annotations

import logging
import urllib.parse
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import accounts, fleet, hostprobe_client, jobs, testcheck
from app.db import get_session
from app.deps import require_admin
from app.models import Job, Project
from app.paperclip import Paperclip

log = logging.getLogger("app.api.projects")

# M4.5a-2 (ADR 0020): the statuses a job carries on from by itself. `needs_approval` is deliberately not
# here: that job is already waiting for you, and `agent_check` refuses it at the next launch.
WOULD_RUN = ("queued", "running", "waiting_reset")

router = APIRouter(tags=["projects"], dependencies=[Depends(require_admin)])


class AccountsIn(BaseModel):
    """{cli: account}; "default" or a missing CLI = the agent's choice."""

    accounts: dict[str, str] = Field(default_factory=dict, max_length=8)


class ProjectIn(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    name: str | None = Field(default=None, max_length=120)


class TestsIn(BaseModel):
    """M4.5b (ADR 0024): the command Switchboard runs after a job's last run (null turns it off), and whether
    the tests may use the network (off unless you turn it on)."""

    command: str | None = Field(default=None, max_length=400)
    network: StrictBool | None = None


class PrivateIn(BaseModel):
    """`private` on means everything for this project stays on this machine (ADR 0020). Turning it on
    while cloud jobs are live needs `confirm`, because those jobs are stopped or handed back to you."""

    private: bool
    confirm: bool = False


def project_json(p: Project, active: int = 0, total: int = 0) -> dict[str, Any]:
    return {
        "id": p.id,
        "name": p.name,
        "path": p.path,
        "slug": p.slug,
        "head_branch": p.head_branch,
        "created_at": p.created_at.isoformat(),
        "active_jobs": active,
        "jobs": total,
        "accounts": p.accounts or {},  # M6.5: {cli: account} this project's jobs use (wins over the agent's)
        "private": bool(p.private),  # M4.5a-2 (ADR 0020): local agents and local models only
        "tests": testcheck.settings_json(p),  # M4.5b (ADR 0024)
    }


async def _counts(session: AsyncSession) -> dict[int, tuple[int, int]]:
    rows = (
        await session.execute(
            select(
                Job.project_id,
                func.count().filter(Job.status.in_(jobs.ACTIVE)),
                func.count(),
            ).group_by(Job.project_id)
        )
    ).all()
    return {r[0]: (int(r[1]), int(r[2])) for r in rows}


@router.get("/projects")
async def list_projects(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    rows = (
        await session.scalars(select(Project).where(Project.removed_at.is_(None)).order_by(Project.name))
    ).all()
    counts = await _counts(session)
    return {"projects": [project_json(p, *counts.get(p.id, (0, 0))) for p in rows]}


@router.post("/projects", status_code=201)
async def add_project(body: ProjectIn, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    status, info = await hostprobe_client.call("POST", "/git/inspect", {"path": body.path})
    if status == 503:
        raise HTTPException(
            503, "hostprobe isn't answering, so the folder can't be checked: start it and retry"
        )
    if status != 200:
        raise HTTPException(400 if status < 500 else 502, info.get("error") or "couldn't check that folder")
    if not info.get("is_repo"):
        raise HTTPException(
            400, "That folder isn't a git repository: agents work on a new branch, so it needs git"
        )
    if not info.get("is_top"):
        raise HTTPException(400, f"Add the repository's top folder instead: {info.get('top')}")
    if info.get("is_self"):
        raise HTTPException(
            403,
            "That is the Switchboard repository itself. Agents can't work on the app that runs them; "
            "use another folder.",
        )
    if not info.get("has_commits"):
        raise HTTPException(400, "The repository has no commits yet: commit once, then add it")
    path = str(info["path"])
    existing = await session.scalar(select(Project).where(Project.path == path))
    if existing:
        existing.removed_at = None  # adding it again restores it
        existing.head_branch = info.get("head_branch")
        await session.commit()
        return project_json(existing)
    name = (body.name or path.rstrip("/").rsplit("/", 1)[-1])[:120]
    base = jobs.slugify(name)
    slug, n = base, 2
    while await session.scalar(select(Project.id).where(Project.slug == slug)):
        slug, n = f"{base}-{n}", n + 1
    p = Project(name=name, path=path, slug=slug, head_branch=info.get("head_branch"))
    session.add(p)
    await session.commit()
    return project_json(p)


@router.delete("/projects/{project_id}")
async def remove_project(project_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        return {"removed": True}  # already gone = success
    active = await session.scalar(
        select(func.count()).select_from(Job).where(Job.project_id == p.id, Job.status.in_(jobs.ACTIVE))
    )
    if active:
        raise HTTPException(409, f"{active} job(s) are still active in this project: stop them first")
    p.removed_at = jobs.now()
    await session.commit()
    return {"removed": True}


@router.get("/projects/{project_id}/worktrees")
async def worktrees(project_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """The project's job worktrees and their disk use, read only (Settings → Projects)."""
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    status, data = await hostprobe_client.call(
        "GET", "/git/worktrees?" + urllib.parse.urlencode({"project": p.path, "slug": p.slug})
    )
    if status != 200:
        raise HTTPException(
            503 if status in (0, 503) else 502,
            data.get("error") or "hostprobe couldn't list the worktrees: is it running?",
        )
    return {**data, "keep": await jobs.keep_per_project(session)}


@router.post("/projects/{project_id}/cleanup")
async def cleanup(project_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """Apply worktree retention now and report what's left and its disk use."""
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    return await jobs.retention(session, p)


@router.put("/projects/{project_id}/accounts")
async def set_accounts(
    project_id: int, body: AccountsIn, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    """Which account each subscription CLI uses for this project's new jobs (M6.5, ADR 0013). Jobs already
    created keep theirs."""
    reg = await fleet.refresh(session)
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    chosen: dict[str, str] = {}
    for cli, name in body.accounts.items():
        try:
            await accounts.validate_choice(session, reg, cli, name)
        except accounts.AccountError as e:
            raise HTTPException(e.status, e.message) from e
        if accounts.key(name) != accounts.DEFAULT:
            chosen[cli] = name
    p.accounts = chosen or None
    await session.commit()
    return project_json(p)


@router.get("/projects/{project_id}/private-impact")
async def private_impact(project_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """What turning Private on would do to this project's live jobs (ADR 0020). The switch shows this
    list and asks before anything is stopped."""
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    reg = await fleet.refresh(session)
    return {"private": bool(p.private), **await _impact(session, reg, p)}


async def _impact(session: AsyncSession, reg: Any, p: Project) -> dict[str, Any]:
    """The live jobs a private switch would end, split into the ones that are running right now (stopped)
    and the ones that have not started their next run (handed back to you).

    This answers "what *would* happen", so it asks whether each job's agent is local rather than going
    through `jobs.private_block` (which says nothing until the project already is private).

    Only jobs that would run **without you doing anything** are listed. One already waiting at a gate
    cannot run until you approve it, and the check before every run launch refuses it then — so listing
    it here would mean ending a job that has already stopped, and the question would come back every
    time the switch was used."""
    rows = (
        await session.scalars(
            select(Job).where(Job.project_id == p.id, Job.status.in_(WOULD_RUN)).order_by(Job.id)
        )
    ).all()
    # A job whose agent has since left the fleet counts too: it can't be proved local any more.
    affected = [j for j in rows if not getattr(reg.agents.get(j.agent), "local", False)]
    return {
        "jobs": [
            {
                "id": j.id,
                "title": j.title,
                "agent": reg.label(j.agent),
                "status": j.status,
                "action": "stopped" if j.status == "running" else "needs_you",
            }
            for j in affected
        ]
    }


@router.put("/projects/{project_id}/private")
async def set_private(
    project_id: int, body: PrivateIn, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    """Turn this project's Private switch on or off (ADR 0020).

    On: only agents declared `local: true` may work here, paid overflow is refused, and the project's
    jobs are recorded as private. Live jobs on a cloud agent are listed first and need `confirm`: the
    running one is stopped, the rest are handed back to you ("Project became private"). Off again does
    not restart them."""
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    reg = await fleet.refresh(session)
    if bool(p.private) == body.private:
        return {**project_json(p), "stopped": [], "handed_back": []}
    impact = await _impact(session, reg, p) if body.private else {"jobs": []}
    if impact["jobs"] and not body.confirm:
        raise HTTPException(
            409,
            {
                "code": "private_affects_jobs",
                "message": (
                    f"{len(impact['jobs'])} job(s) in this project are running on a cloud agent. "
                    "Turning Private on stops them."
                ),
                "jobs": impact["jobs"],
            },
        )
    p.private = body.private
    await session.commit()
    stopped, handed_back = [], []
    if body.private and impact["jobs"]:
        pc = Paperclip()
        try:
            for row in impact["jobs"]:
                job = await session.get(Job, row["id"])
                if job is None or job.status in jobs.TERMINAL:
                    continue
                try:
                    await jobs.became_private(session, pc, job)
                except Exception:  # noqa: BLE001 - one stubborn job must not block the switch
                    log.exception("project %s: job %s not ended cleanly", p.id, job.id)
                    continue
                (stopped if row["action"] == "stopped" else handed_back).append(job.id)
        finally:
            await pc.aclose()
    return {**project_json(p), "stopped": stopped, "handed_back": handed_back}


@router.get("/projects/{project_id}/tests")
async def get_tests(project_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """The project's test command, and a suggestion read from its tracked files (never saved by itself)."""
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    globs, reads = testcheck.suggest_patterns()
    status, res = await hostprobe_client.call(
        "POST", "/git/files", {"project": p.path, "patterns": globs, "read": reads}, timeout=30
    )
    suggestion = None
    if status == 200:
        files = {f["path"]: f["text"] for f in res.get("files") or []}
        suggestion = testcheck.suggest(list(res.get("paths") or []), files)
    return {**testcheck.settings_json(p), "suggestion": suggestion, "checked": status == 200}


@router.put("/projects/{project_id}/tests")
async def set_tests(
    project_id: int, body: TestsIn, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    p = await session.get(Project, project_id)
    if p is None or p.removed_at is not None:
        raise HTTPException(404, "no such project")
    try:
        out = testcheck.update(p, body.model_dump(exclude_unset=True))
    except testcheck.TestSettingsError as e:
        raise HTTPException(400, str(e)) from e
    await session.commit()
    return out
