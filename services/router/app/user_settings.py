"""Owner settings that override config/rules.yaml defaults (M1.5 Settings page).

rules.yaml is mounted read-only and stays the source of the defaults; these overrides live in
`system_meta` (key `settings`), the same pattern as onboarding and credits. Only three values:
- `max_cost_usd`: per-request cap. Rules with their own lower cap keep it (the stricter one wins).
- `daily_cap_usd`: daily cap (UTC day).
- `private_by_default`: the composer starts new chats with Private on. It is a default, not a lock:
  the person can still switch it off for one chat (a private thread stays private once started).
- `explore` (M3a, off): let the recommender try models with fewer than 5 samples.
- `auto_private` (M3a, on): messages the classifier finds sensitive stay local (Privacy section).
- `approval_expiry_h` (M4b, 24): a job waiting longer for your approval is stopped (0 = never).
- `keep_worktrees_per_project` (M4b): finished jobs' worktrees kept per project (default from agents.yaml).
- `overflow_enabled`, `overflow_monthly_usd`, `overflow_model` (M6.5): paid overflow, off by default.
- `media_*` (M5a): Studio's paid toggle (off), per-image maximum, daily cap, local size (config/media.yaml).
"""

import json
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SystemMeta

KEY = "settings"
FIELDS = (
    "max_cost_usd",
    "daily_cap_usd",
    "private_by_default",
    "explore",
    "auto_private",
    # M4b jobs: how long a job may wait for your approval (hours, 0 = never expire) and how many finished
    # jobs' worktrees to keep per project (agents.yaml `worktrees.keep_per_project` is the default).
    "approval_expiry_h",
    "keep_worktrees_per_project",
    # M6.5 paid overflow (ADR 0015): off by default; a monthly budget in USD and the paid model (a LiteLLM
    # alias of a paid provider) are required to turn it on.
    "overflow_enabled",
    "overflow_monthly_usd",
    "overflow_model",
    # M5a Studio (Settings -> Studio): paid images off by default; a per-image maximum and a daily cap (UTC)
    # in USD; the local size class (config/media.yaml `size_classes`). Defaults come from config/media.yaml.
    "media_paid_enabled",
    "media_max_image_usd",
    "media_daily_cap_usd",
    "media_local_size",
)


async def load(session: AsyncSession) -> dict[str, Any]:
    row = await session.get(SystemMeta, KEY)
    if not row:
        return {}
    try:
        data = json.loads(row.value)
    except ValueError:
        return {}
    return {k: data[k] for k in FIELDS if data.get(k) is not None}


async def save(session: AsyncSession, patch: dict[str, Any]) -> dict[str, Any]:
    """Partial update; a value of None removes the override (back to rules.yaml)."""
    cur = await load(session)
    for k, v in patch.items():
        if k not in FIELDS:
            continue
        if v is None:
            cur.pop(k, None)
        else:
            cur[k] = v
    row = await session.get(SystemMeta, KEY)
    if row is None:
        session.add(SystemMeta(key=KEY, value=json.dumps(cur)))
    else:
        row.value = json.dumps(cur)
    await session.commit()
    return cur
