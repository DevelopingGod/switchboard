"""Does this local model actually emit tool calls? (M4.5a-2, ADR 0021)

An agent is a tool-calling loop. A model that cannot produce a real `tool_calls` response can still look
busy — it writes the call out as a JSON code fence and the agent harness ignores it — so the job burns a
run and changes nothing. Measured on an RTX 3050 4 GB (docs/m45a2.md): `qwen2.5-coder:3b` and
`qwen2.5-coder:7b` both do exactly that, while `qwen3:4b-instruct-2507` returns proper `tool_calls`.

So before `opencode-local` is offered, its model is asked one tiny question with one tool and the answer
is checked. The result is kept in `system_meta` per model (with the time), and is re-taken when the model
changes — on hire, and whenever the local-model profile changes. A model that fails is not hidden: the
agent is listed as unavailable with this reason, so the owner can see what happened and pick another.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app import litellm_calls
from app.litellm_admin import LiteLLMAdmin
from app.models import SystemMeta

log = logging.getLogger("app.tool_probe")

KEY = "tool_call_probe"
TIMEOUT_S = 120.0

TOOL = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read a file from disk.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "the file to read"}},
            "required": ["path"],
        },
    },
}
ASK = "Read the file mathutils.py. Use the tool; do not answer in words."


def failed_reason(model: str) -> str:
    return (
        f"{model} doesn't make real tool calls: asked to use one, it wrote the call out as text instead. "
        "An agent can't work with that. Pick another model in Settings → Local models — the qwen3 instruct "
        "family does make them, the qwen2.5-coder builds don't."
    )


async def run(alias: str, model: str) -> dict[str, Any]:
    """Ask `alias` to use one tool. Never raises: an unreachable model is `ok: None` (unknown)."""
    out: dict[str, Any] = {"model": model, "at": datetime.now(UTC).isoformat(), "ok": None, "detail": None}
    body = {
        "model": alias,
        "messages": [{"role": "user", "content": ASK}],
        "tools": [TOOL],
        "tool_choice": "auto",
        "max_tokens": 200,
        "disable_fallbacks": True,  # the point is this model, not whatever would stand in for it
    }
    litellm_calls.tag_body(body)
    admin = LiteLLMAdmin()
    try:
        r = await admin.client.post(
            "/v1/chat/completions",
            json=body,
            timeout=TIMEOUT_S,
            headers=litellm_calls.headers(litellm_calls.new_id("test")),
        )
        if r.status_code >= 400:
            out["detail"] = f"the model answered HTTP {r.status_code}"
            return out
        answer = r.json()
    except Exception as e:  # noqa: BLE001 - the probe reports, it never breaks the caller
        out["detail"] = f"couldn't reach the model ({type(e).__name__})"
        return out
    finally:
        await admin.aclose()
    message = ((answer.get("choices") or [{}])[0] or {}).get("message") or {}
    calls = message.get("tool_calls") or []
    if calls:
        out["ok"] = True
        out["detail"] = str((calls[0].get("function") or {}).get("name"))
        return out
    text = (message.get("content") or "").strip()
    if not text:
        # No call and nothing said: the model was probably still loading (changing `num_ctx` makes Ollama
        # load the model again). That is not evidence against it, so the answer stays unknown and the
        # probe is taken again later rather than marking a good model broken.
        out["detail"] = "answered with nothing; probably still loading"
        return out
    out["ok"] = False
    out["detail"] = f"answered with text instead: {text[:140]}"
    return out


async def load(session: AsyncSession) -> dict[str, Any]:
    row = await session.get(SystemMeta, KEY)
    if not row:
        return {}
    try:
        return json.loads(row.value)
    except ValueError:
        return {}


async def save(session: AsyncSession, result: dict[str, Any]) -> None:
    row = await session.get(SystemMeta, KEY)
    if row is None:
        session.add(SystemMeta(key=KEY, value=json.dumps(result)))
    else:
        row.value = json.dumps(result)
    await session.commit()


async def ensure(session: AsyncSession, alias: str, model: str, force: bool = False) -> dict[str, Any]:
    """The probe's result for `model`, taking it now when it is for another model (the profile changed),
    when it is unknown, or when `force` (the owner asked for a re-check)."""
    kept = await load(session)
    if not force and kept.get("model") == model and kept.get("ok") is not None:
        return kept
    result = await run(alias, model)
    await save(session, result)
    log.info("tool-call probe: %s -> %s (%s)", model, result["ok"], result["detail"])
    return result


def unavailable(result: dict[str, Any], model: str) -> str | None:
    """Why an agent on this model can't be offered, or None. An unknown result never blocks: the owner
    is told what happened at the time rather than having the agent silently vanish."""
    if not result or result.get("model") != model or result.get("ok") is not False:
        return None
    return failed_reason(model)
