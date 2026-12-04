"""Studio images API (M5a, ADR 0026).

GET    /media/options              models in groups with licences, what each can do now, free left, settings
POST   /media/plan                 route without running: who would make it, its cost or the free amount used
POST   /media/generate   (admin)   make 1-4 images (policy first; private stays local)
GET    /media?cursor=&limit=       the gallery, newest first (keyset paging)
GET    /media/{id}                 one item
GET    /media/{id}/file  ?download=1
GET    /media/{id}/thumb
DELETE /media/{id}       (admin)   gone already = success
GET    /media/settings  / PUT (admin)   Settings -> Studio
GET    /media/local                the local image model's status (install size, licences, free disk)
POST   /media/local/install  (admin) | /media/local/remove (admin) | GET /media/local/jobs/{id}
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app import hostprobe_client, user_settings
from app.db import get_session
from app.deps import require_admin
from app.errors import problem
from app.media import config as mconfig
from app.media import service, store

router = APIRouter()

IMAGE_CSP = "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox"


class GenerateIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    aspect: str = "1:1"
    count: int = Field(default=1, ge=1, le=4)
    model: str = "auto"
    private: bool = False
    seed: int | None = Field(default=None, ge=0, lt=2**31)


class StudioSettingsIn(BaseModel):
    paid_enabled: bool | None = None
    max_image_usd: float | None = Field(default=None, ge=0, le=5)
    daily_cap_usd: float | None = Field(default=None, ge=0, le=100)
    local_size: str | None = None


def _err(e: service.MediaError) -> HTTPException:
    exc = problem(e.status, e.code, e.message)
    if e.extra:
        exc.detail = {**exc.detail, **e.extra}  # type: ignore[dict-item]
    return exc


def _local_model(cfg: mconfig.MediaConfig) -> mconfig.MediaModel | None:
    return next((m for m in cfg.models if m.group == "local" and m.pack), None)


@router.get("/media/options")
async def options(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    cfg = mconfig.load()
    s = await service.studio_settings(session, cfg)
    avail = await service.availability(session, cfg)
    groups = []
    for g in cfg.order:
        models = []
        for m in cfg.by_group(g):
            a = avail.get(m.id)
            models.append(
                {
                    "id": m.id,
                    "name": m.name,
                    "provider": m.provider,
                    "group": m.group,
                    "licence": m.licence,
                    "terms": m.terms,
                    "price_usd": m.price_usd or None,
                    "aspects": [x for x in cfg.aspects if m.size(x, cfg, s.local_size) is not None],
                    "available": bool(a and a.ok),
                    "reason": None if a and a.ok else (a.reason if a else "not set up"),
                    "free_left": a.free_left if a else None,
                    "free_daily": m.free_daily_neurons,
                }
            )
        groups.append({"id": g, "models": models})
    return {
        "aspects": list(cfg.aspects),
        "groups": groups,
        "settings": _settings_view(s, cfg),
        "resets_at": service.next_reset().isoformat(),
    }


def _settings_view(s: Any, cfg: mconfig.MediaConfig) -> dict[str, Any]:
    return {
        "paid_enabled": s.paid_enabled,
        "max_image_usd": s.max_image_usd,
        "daily_cap_usd": s.daily_cap_usd,
        "spent_today_usd": round(s.spent_today_usd, 4),
        "local_size": s.local_size,
        "local_sizes": list(cfg.size_classes),
    }


@router.post("/media/plan")
async def plan(body: GenerateIn, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    dec, ctx = await service.plan(session, body.model_dump())
    c = dec.first
    return {
        "decision": dec.as_dict(),
        "model": c.model if c else None,
        "label": c.label if c else None,
        "group": c.group if c else None,
        "cost_usd": c.cost_usd if c else None,
        "neurons": c.neurons if c and c.group == "free" else None,
        "free_left": ctx["free_left"].get(c.model) if c else None,
        "spent_today_usd": round(ctx["settings"].spent_today_usd, 4),
        "daily_cap_usd": ctx["settings"].daily_cap_usd,
    }


@router.post("/media/generate", dependencies=[Depends(require_admin)])
async def generate(body: GenerateIn, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    try:
        return await service.generate(session, body.model_dump())
    except service.MediaError as e:
        raise _err(e) from None


@router.get("/media/settings")
async def get_studio_settings(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    cfg = mconfig.load()
    return _settings_view(await service.studio_settings(session, cfg), cfg)


@router.put("/media/settings", dependencies=[Depends(require_admin)])
async def put_studio_settings(
    body: StudioSettingsIn, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    cfg = mconfig.load()
    patch: dict[str, Any] = {}
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "local_size" and v is not None and v not in cfg.size_classes:
            raise problem(400, "bad_size", f"Pick one of {', '.join(cfg.size_classes)}.")
        patch[f"media_{k}"] = v
    await user_settings.save(session, patch)
    await session.commit()
    return _settings_view(await service.studio_settings(session, cfg), cfg)


# --- local image model --------------------------------------------------------------------------------------
@router.get("/media/local")
async def local_status(verify: bool = False) -> dict[str, Any]:
    m = _local_model(mconfig.load())
    if m is None:
        raise problem(404, "no_local_model", "No local image model is configured (config/media.yaml).")
    if verify:
        code, data = await hostprobe_client.call("GET", f"/images/models/{m.pack}?verify=1", timeout=600)
        service.forget_local_status()
        if code != 200:
            raise problem(503, "hostprobe", data.get("error") or "hostprobe isn't running")
        return {**data, "model": m.id, "licence": m.licence}
    data = await service.local_status(m.pack or "", fresh=True)
    return {**data, "model": m.id, "licence": m.licence}


@router.post("/media/local/install", dependencies=[Depends(require_admin)])
async def local_install() -> dict[str, Any]:
    m = _local_model(mconfig.load())
    if m is None:
        raise problem(404, "no_local_model", "No local image model is configured.")
    code, data = await hostprobe_client.call("POST", f"/images/models/{m.pack}/install", timeout=30)
    service.forget_local_status()
    if code not in (200, 202):
        raise problem(
            code if code >= 400 else 502, "install_failed", data.get("error") or "The install didn't start."
        )
    return data


@router.get("/media/local/jobs/{job_id}")
async def local_job(job_id: str) -> dict[str, Any]:
    if not job_id.replace("-", "").replace("_", "").isalnum():
        raise problem(400, "bad_job", "Invalid job id.")
    code, data = await hostprobe_client.call("GET", f"/images/jobs/{job_id}", timeout=15)
    if code != 200:
        raise problem(code if code >= 400 else 502, "job", data.get("error") or "Unknown job.")
    if data.get("state") != "running":
        service.forget_local_status()
    return data


@router.post("/media/local/jobs/{job_id}/cancel", dependencies=[Depends(require_admin)])
async def local_job_cancel(job_id: str) -> dict[str, Any]:
    if not job_id.replace("-", "").replace("_", "").isalnum():
        raise problem(400, "bad_job", "Invalid job id.")
    code, data = await hostprobe_client.call("POST", f"/images/jobs/{job_id}/cancel", timeout=15)
    return data


@router.post("/media/local/remove", dependencies=[Depends(require_admin)])
async def local_remove() -> dict[str, Any]:
    m = _local_model(mconfig.load())
    if m is None:
        return {"removed": False}
    code, data = await hostprobe_client.call("POST", f"/images/models/{m.pack}/remove", timeout=120)
    service.forget_local_status()
    if code != 200:
        raise problem(
            code if code >= 400 else 502, "remove_failed", data.get("error") or "Couldn't remove it."
        )
    return data


# --- gallery ------------------------------------------------------------------------------------------------
@router.get("/media")
async def list_media(
    cursor: str | None = None, limit: int = 24, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    try:
        return await service.list_items(session, cursor, limit)
    except service.MediaError as e:
        raise _err(e) from None


@router.get("/media/{item_id}")
async def get_media(item_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    try:
        return service.as_dict(await service.get_item(session, item_id))
    except service.MediaError as e:
        raise _err(e) from None


def _bytes(path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        raise problem(404, "gone", "The image file is gone.") from None


@router.get("/media/{item_id}/file")
async def media_file(
    item_id: int, download: bool = False, session: AsyncSession = Depends(get_session)
) -> Response:
    try:
        item = await service.get_item(session, item_id)
    except service.MediaError as e:
        raise _err(e) from None
    ext = store.ext_for(item.mime)
    data = _bytes(store.file_path(item.sha256, ext))
    name = f"switchboard-{item.id}.{ext}"
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=86400, immutable",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Security-Policy": IMAGE_CSP,
        "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{name}"',
    }
    return Response(data, media_type=item.mime, headers=headers)


@router.get("/media/{item_id}/thumb")
async def media_thumb(item_id: int, session: AsyncSession = Depends(get_session)) -> Response:
    try:
        item = await service.get_item(session, item_id)
    except service.MediaError as e:
        raise _err(e) from None
    data = _bytes(store.thumb_path(item.sha256))
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=86400, immutable",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Security-Policy": IMAGE_CSP,
    }
    return Response(data, media_type="image/webp", headers=headers)


@router.delete("/media/{item_id}", dependencies=[Depends(require_admin)])
async def delete_media(item_id: int, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    removed = await service.delete_item(session, item_id)
    return {"id": item_id, "removed": removed}
