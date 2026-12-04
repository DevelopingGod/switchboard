"""Which image model makes this image (M5a, ADR 0026). Pure: the caller gathers availability and spend.

- Private (the toggle, or a secret found in the prompt) -> local models only. No cloud fallback, ever.
- Auto: groups in `order` (free -> local -> paid); every model skipped is recorded with its reason.
- Free: only while the day's free amount covers this request (estimated before, real usage after).
- Paid: only when paid images are on, the model's price is within the per-image maximum, and the request fits
  the day's cap (UTC). Price is known before generating, so the cost is shown before Generate.
- A model the user picked by hand is the only candidate (no silent switch to another provider).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.media.config import MediaConfig, MediaModel


@dataclass
class Availability:
    ok: bool
    code: str | None = None  # not_configured | unavailable | quota
    reason: str | None = None
    free_left: float | None = None  # neurons left today (free models)


@dataclass
class Settings:
    paid_enabled: bool = False
    max_image_usd: float = 0.05
    daily_cap_usd: float = 1.0
    spent_today_usd: float = 0.0
    local_size: str = "local-768"


@dataclass
class Candidate:
    model: str
    provider: str
    group: str
    label: str
    width: int
    height: int
    cost_usd: float
    neurons: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Skip:
    model: str
    label: str
    code: str
    reason: str


@dataclass
class Decision:
    candidates: list[Candidate] = field(default_factory=list)
    skipped: list[Skip] = field(default_factory=list)
    private: bool = False
    private_reason: str | None = None  # toggle | secret
    error: str | None = None
    error_code: str | None = None

    @property
    def first(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

    def why(self) -> list[str]:
        """Plain sentences for "Why this?"."""
        out = []
        if self.private_reason == "secret":
            out.append("Your prompt looks like it contains a secret, so it stays on this computer.")
        elif self.private:
            out.append("Private is on, so only a model on this computer can make it.")
        c = self.first
        if c:
            what = {
                "free": "a free model with enough of today's free amount left",
                "local": "made on your GPU, nothing sent anywhere",
                "paid": f"a paid model (${c.cost_usd:.2f}), because paid images are on",
            }[c.group]
            out.append(f"{c.label}: {what}.")
        out += [f"Skipped {s.label}: {s.reason}" for s in self.skipped]
        return out

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidates": [c.as_dict() for c in self.candidates],
            "skipped": [asdict(s) for s in self.skipped],
            "private": self.private,
            "private_reason": self.private_reason,
            "error": self.error,
            "error_code": self.error_code,
            "why": self.why(),
        }


def _size(m: MediaModel, aspect: str, cfg: MediaConfig, s: Settings) -> tuple[int, int] | None:
    return m.size(aspect, cfg, s.local_size if m.group == "local" else None)


def _check(
    m: MediaModel, aspect: str, count: int, cfg: MediaConfig, avail: dict[str, Availability], s: Settings
) -> Candidate | Skip:
    a = avail.get(m.id) or Availability(False, "not_configured", "not set up")
    if not a.ok:
        return Skip(m.id, m.name, a.code or "unavailable", a.reason or "not available")
    wh = _size(m, aspect, cfg, s)
    if wh is None:
        sq = " (it makes square images only)" if m.fixed else ""
        return Skip(m.id, m.name, "aspect", f"can't make {aspect}{sq}")
    w, h = wh
    neurons = m.neurons_for(w, h, count)
    cost = round(m.price_usd * count, 4)
    if m.group == "free" and a.free_left is not None and neurons > a.free_left:
        return Skip(m.id, m.name, "quota", f"today's free amount is used up ({a.free_left:.0f} neurons left)")
    if m.group == "paid":
        if not s.paid_enabled:
            return Skip(m.id, m.name, "paid_off", "paid images are off (Settings → Studio)")
        if m.price_usd > s.max_image_usd:
            return Skip(
                m.id,
                m.name,
                "over_cap",
                f"${m.price_usd:.2f} an image is above your ${s.max_image_usd:.2f} maximum",
            )
        if s.spent_today_usd + cost > s.daily_cap_usd + 1e-9:
            left = max(0.0, s.daily_cap_usd - s.spent_today_usd)
            return Skip(m.id, m.name, "over_cap", f"${cost:.2f} would pass today's cap (${left:.2f} left)")
    return Candidate(m.id, m.provider, m.group, m.name, w, h, cost, neurons)


def decide(
    cfg: MediaConfig,
    *,
    choice: str,
    aspect: str,
    count: int,
    private: bool,
    private_reason: str | None,
    avail: dict[str, Availability],
    settings: Settings,
) -> Decision:
    d = Decision(private=private, private_reason=private_reason if private else None)
    if aspect not in cfg.aspects:
        d.error, d.error_code = f"Pick one of {', '.join(cfg.aspects)}.", "bad_aspect"
        return d
    if choice != "auto":
        m = cfg.get(choice)
        if m is None:
            d.error, d.error_code = "That model isn't in Studio's list.", "unknown_model"
            return d
        if private and m.group != "local":
            d.error_code = "private_local_only"
            d.error = f"This is private, so it can only be made on this computer. {m.name} is a cloud model."
            return d
        r = _check(m, aspect, count, cfg, avail, settings)
        if isinstance(r, Skip):
            d.skipped.append(r)
            d.error, d.error_code = f"{m.name} can't make it now: {r.reason}", r.code
        else:
            d.candidates.append(r)
        return d
    groups = ["local"] if private else list(cfg.order)
    for g in groups:
        for m in cfg.by_group(g):
            r = _check(m, aspect, count, cfg, avail, settings)
            (d.skipped if isinstance(r, Skip) else d.candidates).append(r)  # type: ignore[arg-type]
    if not d.candidates:
        if private:
            d.error_code = "no_local_images"
            d.error = (
                "This is private, so it can only be made on this computer, and local images aren't ready "
                "(Settings → Local models). Private prompts are never sent to the cloud."
            )
        else:
            d.error_code = "no_image_model"
            d.error = (
                "No image model can make this now. Connect Cloudflare (free), install local images, "
                "or turn on paid images."
            )
    return d
