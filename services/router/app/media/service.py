"""Studio images, end to end (M5a, ADR 0026): policy -> privacy -> route -> provider -> store -> rows.

Every Generate writes one `requests` row (kind `media`, its "Why this?" in `decision_json`), one `costs` row
(source `router`, kind `media`: $ for paid, neurons as `units` for Cloudflare, $0 for local) and one
`media_items` row per image. A refused prompt writes a request row with status `refused` and no prompt.
This module is the API M5.5 (Content Studio) reuses: `generate()`, `list_items()`, `delete_item()`.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import secrets as pysecrets
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import hostprobe_client, ollama, secrets, user_settings
from app.media import config as mconfig
from app.media import policy, store
from app.media.providers import Generated, MediaProviderError, cloudflare, xai
from app.media.route import Availability, Candidate, Decision, Settings, Skip, decide
from app.models import Cost, MediaItem, Request, SystemMeta
from app.registry import load_registry
from app.routing import secrets_detect

log = logging.getLogger("app.media")

LOCAL_POLL_S = 1.0
LOCAL_TIMEOUT_S = 660
EXHAUSTED_KEY = "media_exhausted:{}"  # system_meta: the UTC date a provider said its free amount was used up
_local_lock = asyncio.Lock()
_local_cache: tuple[float, dict[str, Any]] | None = None
LOCAL_CACHE_S = 20


class MediaError(Exception):
    def __init__(self, status: int, code: str, message: str, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra or {}


def day_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def next_reset(now: datetime | None = None) -> datetime:
    return day_start(now) + timedelta(days=1)


# --- settings and spend -------------------------------------------------------------------------------------
async def studio_settings(session: AsyncSession, cfg: mconfig.MediaConfig | None = None) -> Settings:
    cfg = cfg or mconfig.load()
    d, saved = cfg.defaults, await user_settings.load(session)
    size = saved.get("media_local_size", d.get("local_size", "local-768"))
    return Settings(
        paid_enabled=bool(saved.get("media_paid_enabled", d.get("paid_enabled", False))),
        max_image_usd=float(saved.get("media_max_image_usd", d.get("max_image_usd", 0.05))),
        daily_cap_usd=float(saved.get("media_daily_cap_usd", d.get("daily_cap_usd", 1.0))),
        spent_today_usd=await spent_today(session),
        local_size=size if size in cfg.size_classes else "local-768",
    )


async def spent_today(session: AsyncSession) -> float:
    v = await session.scalar(
        select(func.coalesce(func.sum(Cost.cost_usd), 0)).where(
            Cost.kind == "media", Cost.created_at >= day_start()
        )
    )
    return float(v or 0)


async def neurons_today(session: AsyncSession, provider: str = "cloudflare") -> float:
    v = await session.scalar(
        select(func.coalesce(func.sum(Cost.units), 0)).where(
            Cost.kind == "media", Cost.provider == provider, Cost.created_at >= day_start()
        )
    )
    return float(v or 0)


async def _exhausted(session: AsyncSession, provider: str) -> bool:
    row = await session.get(SystemMeta, EXHAUSTED_KEY.format(provider))
    return bool(row and row.value == day_start().date().isoformat())


async def _mark_exhausted(session: AsyncSession, provider: str) -> None:
    key = EXHAUSTED_KEY.format(provider)
    row = await session.get(SystemMeta, key)
    if row is None:
        session.add(SystemMeta(key=key, value=day_start().date().isoformat()))
    else:
        row.value = day_start().date().isoformat()


# --- availability -------------------------------------------------------------------------------------------
async def local_status(pack: str, fresh: bool = False) -> dict[str, Any]:
    """hostprobe's view of the local image model (cached briefly: it stats a few files on a Windows drive)."""
    global _local_cache
    if not fresh and _local_cache and time.monotonic() - _local_cache[0] < LOCAL_CACHE_S:
        cached = _local_cache[1]
        if cached.get("id") == pack:
            return cached
    code, data = await hostprobe_client.call("GET", f"/images/models/{pack}", timeout=30)
    if code != 200:
        data = {
            "id": pack,
            "installed": False,
            "supported": None,
            "reason": data.get("error") or "hostprobe isn't running",
        }
    _local_cache = (time.monotonic(), data)
    return data


def forget_local_status() -> None:
    global _local_cache
    _local_cache = None


async def availability(session: AsyncSession, cfg: mconfig.MediaConfig) -> dict[str, Availability]:
    reg = load_registry()
    out: dict[str, Availability] = {}
    for m in cfg.models:
        if m.group == "local":
            st = await local_status(m.pack or "")
            if st.get("installed"):
                out[m.id] = Availability(True)
            elif st.get("supported") is False:
                out[m.id] = Availability(False, "unavailable", st.get("reason") or "not available here")
            else:
                why = st.get("problem") or st.get("reason") or "not installed (Settings → Local models)"
                out[m.id] = Availability(False, "not_configured", why)
            continue
        p = reg.get(m.provider)
        if p is None or await secrets.load_key(session, m.provider) is None:
            out[m.id] = Availability(
                False, "not_configured", f"{p.name if p else m.provider} isn't connected"
            )
            continue
        if m.group == "free" and m.free_daily_neurons:
            if await _exhausted(session, m.provider):
                out[m.id] = Availability(
                    False, "quota", "today's free amount is used up (resets 00:00 UTC)", 0.0
                )
                continue
            left = max(0.0, float(m.free_daily_neurons) - await neurons_today(session, m.provider))
            out[m.id] = Availability(True, free_left=round(left, 2))
            continue
        out[m.id] = Availability(True)
    return out


async def plan(session: AsyncSession, body: dict[str, Any]) -> tuple[Decision, dict[str, Any]]:
    """Route a request without running it (the cost / "free left today" line above Generate)."""
    cfg = mconfig.load()
    prompt = str(body.get("prompt") or "")
    private_reason = "toggle" if body.get("private") else ("secret" if secrets_detect.find(prompt) else None)
    s = await studio_settings(session, cfg)
    avail = await availability(session, cfg)
    dec = decide(
        cfg,
        choice=str(body.get("model") or "auto"),
        aspect=str(body.get("aspect") or "1:1"),
        count=_count(body.get("count")),
        private=private_reason is not None,
        private_reason=private_reason,
        avail=avail,
        settings=s,
    )
    free = {mid: a.free_left for mid, a in avail.items() if a.free_left is not None}
    return dec, {"settings": s, "free_left": free, "avail": avail}


def _count(v: Any) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 4 else 1


# --- running a candidate ------------------------------------------------------------------------------------
async def _unload_ollama() -> list[str]:
    """Free the GPU for the image model: the 4 GB card can't hold both."""
    names = [m.get("name") or m.get("model") for m in (await ollama.ps() or [])]
    for n in [n for n in names if n]:
        await ollama.unload(n)
    return [n for n in names if n]


async def _run_local(
    m: mconfig.MediaModel, c: Candidate, prompt: str, count: int, seed: int | None
) -> Generated:
    async with _local_lock:
        unloaded = await _unload_ollama()
        body = {"prompt": prompt, "width": c.width, "height": c.height, "count": count, "steps": m.steps or 4}
        if seed is not None:
            body["seed"] = seed
        code, task = await hostprobe_client.call(
            "POST", f"/images/models/{m.pack}/generate", body, timeout=30
        )
        if code not in (200, 202):
            raise MediaProviderError(
                "unavailable", task.get("error") or "the local image model couldn't start"
            )
        deadline = time.monotonic() + LOCAL_TIMEOUT_S
        while task.get("state") == "running":
            if time.monotonic() > deadline:
                await hostprobe_client.call("POST", f"/images/tasks/{task['id']}/cancel")
                raise MediaProviderError("unavailable", "the local image model took too long")
            await asyncio.sleep(LOCAL_POLL_S)
            code, task = await hostprobe_client.call("GET", f"/images/tasks/{task['id']}", timeout=15)
            if code != 200:
                raise MediaProviderError("unavailable", task.get("error") or "lost track of the local image")
        if task.get("state") != "ok":
            raise MediaProviderError("unavailable", task.get("error") or "the local image model stopped")
        res = task["result"]
        folder = store.incoming_dir() / str(res["run_id"])
        try:
            images = [(folder / name).read_bytes() for name in res["files"]]
        finally:
            for p in folder.glob("*"):
                p.unlink(missing_ok=True)
            folder.rmdir() if folder.is_dir() else None
        usage = {k: res.get(k) for k in ("seconds", "vram_peak_mb", "vram_before_mb", "seed", "steps")}
        usage["ollama_unloaded"] = unloaded
        return Generated(images, usage)


async def _run(
    session: AsyncSession, m: mconfig.MediaModel, c: Candidate, prompt: str, count: int, seed: int | None
) -> Generated:
    if m.group == "local":
        return await _run_local(m, c, prompt, count, seed)
    p = load_registry().get(m.provider)
    key = await secrets.load_key(session, m.provider)
    if p is None or key is None:
        raise MediaProviderError("auth", f"{m.provider} isn't connected")
    p = p.with_params(await secrets.load_params(session, m.provider))
    async with httpx.AsyncClient() as client:
        if m.provider == "cloudflare":
            return await cloudflare(
                client, p.base_url or "", key, m.model or "", prompt, count, m.steps or 4, seed
            )
        if m.provider == "xai":
            return await xai(client, p.base_url or "", key, m.model or "", prompt, count)
    raise MediaProviderError("unavailable", f"no image adapter for {m.provider}")


# --- generate -----------------------------------------------------------------------------------------------
def _validate(body: dict[str, Any]) -> tuple[str, int]:
    prompt = body.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise MediaError(400, "prompt_missing", "Describe the image first.")
    if len(prompt) > 2000:
        raise MediaError(400, "prompt_too_long", "Keep the prompt under 2,000 characters.")
    count = body.get("count", 1)
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 4:
        raise MediaError(400, "bad_count", "Make 1 to 4 images at a time.")
    return prompt.strip(), count


async def generate(session: AsyncSession, body: dict[str, Any]) -> dict[str, Any]:
    prompt, count = _validate(body)
    started = time.monotonic()
    verdict = policy.check(prompt)
    if not verdict.allowed:
        session.add(
            Request(
                kind="media",
                intent="image",
                rule_id="policy",
                private=bool(body.get("private")),
                status="refused",
                error=verdict.reason,
                decision_json={"purpose": "image", "why": [verdict.message], "policy": verdict.reason},
            )
        )
        await session.commit()
        raise MediaError(422, "policy_refused", verdict.message or "This prompt can't be used.")
    dec, ctx = await plan(session, {**body, "prompt": prompt, "count": count})
    if dec.error:
        raise MediaError(409, dec.error_code or "no_image_model", dec.error, {"decision": dec.as_dict()})
    cfg = mconfig.load()
    seed = (
        body.get("seed")
        if isinstance(body.get("seed"), int) and not isinstance(body.get("seed"), bool)
        else None
    )
    # A prompt with a secret is stored masked; the local model (the only one allowed) gets it as written.
    stored_prompt = secrets_detect.mask(prompt)[0] if dec.private_reason == "secret" else prompt
    tried: list[Skip] = []
    result: Generated | None = None
    chosen: Candidate | None = None
    last_error: MediaProviderError | None = None
    for c in dec.candidates:
        m = cfg.get(c.model)
        assert m is not None
        try:
            result = await _run(session, m, c, prompt, count, seed)
            chosen = c
            break
        except MediaProviderError as e:
            last_error = e
            tried.append(Skip(c.model, c.label, e.code, e.message))
            if e.code == "quota":
                await _mark_exhausted(session, m.provider)
            if e.code == "refused" or body.get("model", "auto") != "auto":
                break
    latency = int((time.monotonic() - started) * 1000)
    dec.skipped += tried
    if result is None or chosen is None:
        session.add(
            Request(
                kind="media",
                intent="image",
                rule_id="image",
                target=dec.first.model if dec.first else None,
                private=dec.private,
                status="error",
                latency_ms=latency,
                error=last_error.message if last_error else "no model",
                decision_json={"purpose": "image", **dec.as_dict()},
            )
        )
        await session.commit()
        msg = last_error.message if last_error else "No image model could make it."
        raise MediaError(502, last_error.code if last_error else "failed", msg, {"decision": dec.as_dict()})
    dec.candidates = [chosen] + [c for c in dec.candidates if c is not chosen]
    stored = []
    for data in result.images:
        try:
            stored.append(store.save(data))
        except ValueError as e:
            log.warning("media: %s returned an unusable image (%s)", chosen.model, e)
    if not stored:
        raise MediaError(502, "bad_response", f"{chosen.label} returned no usable image.")
    m = cfg.get(chosen.model)
    assert m is not None
    neurons = float(result.usage.get("neurons") or chosen.neurons) if m.group == "free" else 0.0
    cost = Decimal(str(chosen.cost_usd)) if m.group == "paid" else Decimal(0)
    model_name = f"{m.provider}/{m.model or m.pack}"
    req = Request(
        kind="media",
        intent="image",
        rule_id="image",
        target=chosen.model,
        model=model_name,
        private=dec.private,
        status="ok",
        latency_ms=latency,
        prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
        decision_json={
            "purpose": "image",
            "chip": {"provider": m.provider, "label": chosen.label, "group": chosen.group},
            **dec.as_dict(),
            "usage": {k: v for k, v in result.usage.items() if k != "ollama_unloaded"},
            "neurons": neurons or None,
        },
    )
    session.add(req)
    await session.flush()
    batch = pysecrets.token_hex(8)
    session.add(
        Cost(
            request_id=req.id,
            source="router",
            provider=m.provider,
            model=model_name,
            units=neurons if m.group == "free" else float(len(stored)),
            cost_usd=cost,
            list_price_usd=cost,
            kind="media",
            external_id=f"media:{batch}",
        )
    )
    share = (cost / len(stored)).quantize(Decimal("0.000001")) if stored else Decimal(0)
    items = []
    for s in stored:
        item = MediaItem(
            request_id=req.id,
            batch=batch,
            prompt=stored_prompt,
            private=dec.private,
            provider=m.provider,
            model=chosen.model,
            aspect=str(body.get("aspect") or "1:1"),
            width=s.width,
            height=s.height,
            seed=result.usage.get("seed") if m.group == "local" else seed,
            steps=m.steps,
            mime=s.mime,
            bytes=s.bytes,
            sha256=s.sha256,
            cost_usd=share,
        )
        session.add(item)
        items.append(item)
    await session.commit()
    return {
        "batch": batch,
        "request_id": req.id,
        "items": [as_dict(i) for i in items],
        "decision": req.decision_json,
        "cost_usd": float(cost),
        "neurons": neurons or None,
        "usage": {k: v for k, v in result.usage.items() if k != "ollama_unloaded"},
    }


# --- gallery ------------------------------------------------------------------------------------------------
def as_dict(i: MediaItem) -> dict[str, Any]:
    return {
        "id": i.id,
        "batch": i.batch,
        "prompt": i.prompt,
        "private": i.private,
        "provider": i.provider,
        "model": i.model,
        "aspect": i.aspect,
        "width": i.width,
        "height": i.height,
        "seed": i.seed,
        "mime": i.mime,
        "bytes": i.bytes,
        "cost_usd": float(i.cost_usd or 0),
        "request_id": i.request_id,
        "created_at": i.created_at.isoformat() if i.created_at else None,
    }


def encode_cursor(created_at: datetime, iid: int) -> str:
    raw = json.dumps({"t": created_at.isoformat(), "id": iid}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> tuple[datetime, int] | None:
    if not cursor:
        return None
    try:
        d = json.loads(base64.urlsafe_b64decode((cursor + "=" * (-len(cursor) % 4)).encode()))
        return datetime.fromisoformat(d["t"]), int(d["id"])
    except (ValueError, KeyError, TypeError):
        raise MediaError(
            400, "bad_cursor", "That page link is no longer valid; reload the gallery."
        ) from None


async def list_items(session: AsyncSession, cursor: str | None = None, limit: int = 24) -> dict[str, Any]:
    limit = max(1, min(int(limit), 60))
    q = select(MediaItem).order_by(MediaItem.created_at.desc(), MediaItem.id.desc()).limit(limit + 1)
    if (c := decode_cursor(cursor)) is not None:
        t, iid = c
        q = q.where((MediaItem.created_at < t) | ((MediaItem.created_at == t) & (MediaItem.id < iid)))
    rows = list((await session.execute(q)).scalars())
    more = len(rows) > limit
    rows = rows[:limit]
    return {
        "items": [as_dict(r) for r in rows],
        "next": encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    }


async def get_item(session: AsyncSession, item_id: int) -> MediaItem:
    item = await session.get(MediaItem, item_id)
    if item is None:
        raise MediaError(404, "not_found", "That image was deleted.")
    return item


async def delete_item(session: AsyncSession, item_id: int) -> bool:
    """Deleting something already gone is success (returns False)."""
    item = await session.get(MediaItem, item_id)
    if item is None:
        return False
    sha, ext = item.sha256, store.ext_for(item.mime)
    await session.delete(item)
    await session.flush()
    others = await session.scalar(select(func.count()).select_from(MediaItem).where(MediaItem.sha256 == sha))
    await session.commit()
    if not others:
        store.remove(sha, ext)
    return True
