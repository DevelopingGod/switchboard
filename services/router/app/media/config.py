"""config/media.yaml (models, sizes, caps) and config/media-policy.yaml, re-read on every call."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings

GROUPS = ("free", "local", "paid")


@dataclass(frozen=True)
class MediaModel:
    id: str
    provider: str  # cloudflare | local | xai | ...
    group: str  # free | local | paid
    name: str
    licence: str
    terms: str = ""
    model: str | None = None  # the provider's own model id
    pack: str | None = None  # local: the image-model pack (packs/<id>/model.lock.json)
    fixed: tuple[int, int] | None = None
    sizes: tuple[str, ...] = ()
    steps: int | None = None
    price_usd: float = 0.0
    neurons: dict[str, float] = field(default_factory=dict, compare=False)
    free_daily_neurons: float | None = None

    def size(self, aspect: str, cfg: MediaConfig, size_class: str | None = None) -> tuple[int, int] | None:
        """Width, height for an aspect, or None when this model can't make that aspect."""
        if self.fixed:
            w, h = self.fixed
            return (w, h) if aspect == _aspect_of(w, h) else None
        cls = size_class if size_class in self.sizes else (self.sizes[0] if self.sizes else None)
        if cls is None:
            return None
        wh = cfg.size_classes.get(cls, {}).get(aspect)
        return (int(wh[0]), int(wh[1])) if wh else None

    def neurons_for(self, w: int, h: int, count: int) -> float:
        """Cloudflare's published formula: per 512x512 tile, plus per step."""
        if not self.neurons:
            return 0.0
        tile = self.neurons.get("tile", 512)
        tiles = math.ceil(w / tile) * math.ceil(h / tile)
        per = tiles * self.neurons.get("per_tile", 0) + (self.steps or 4) * self.neurons.get("per_step", 0)
        return round(per * count, 2)


@dataclass(frozen=True)
class MediaConfig:
    order: tuple[str, ...]
    aspects: tuple[str, ...]
    size_classes: dict[str, dict[str, list[int]]]
    defaults: dict[str, Any]
    models: tuple[MediaModel, ...]

    def get(self, model_id: str) -> MediaModel | None:
        return next((m for m in self.models if m.id == model_id), None)

    def by_group(self, group: str) -> list[MediaModel]:
        return [m for m in self.models if m.group == group]


def _aspect_of(w: int, h: int) -> str:
    g = math.gcd(w, h)
    return {(1, 1): "1:1", (4, 3): "4:3", (3, 4): "3:4", (16, 9): "16:9"}.get((w // g, h // g), f"{w}:{h}")


def _dir(config_dir: Path | None) -> Path:
    return config_dir or get_settings().config_dir


def load(config_dir: Path | None = None) -> MediaConfig:
    raw = yaml.safe_load((_dir(config_dir) / "media.yaml").read_text()) or {}
    models = []
    for m in raw.get("models") or []:
        if m.get("group") not in GROUPS:
            raise ValueError(f"media model {m.get('id')}: group must be one of {GROUPS}")
        models.append(
            MediaModel(
                id=m["id"],
                provider=m["provider"],
                group=m["group"],
                name=m["name"],
                licence=m.get("licence") or "unknown",
                terms=m.get("terms") or "",
                model=m.get("model"),
                pack=m.get("pack"),
                fixed=tuple(m["fixed"]) if m.get("fixed") else None,  # type: ignore[arg-type]
                sizes=tuple(m.get("sizes") or ()),
                steps=m.get("steps"),
                price_usd=float(m.get("price_usd") or 0),
                neurons=dict(m.get("neurons") or {}),
                free_daily_neurons=m.get("free_daily_neurons"),
            )
        )
    return MediaConfig(
        order=tuple(raw.get("order") or GROUPS),
        aspects=tuple(raw.get("aspects") or ("1:1",)),
        size_classes=raw.get("size_classes") or {},
        defaults=raw.get("defaults") or {},
        models=tuple(models),
    )


def load_policy(config_dir: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((_dir(config_dir) / "media-policy.yaml").read_text()) or {}
