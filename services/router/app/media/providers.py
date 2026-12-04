"""Thin image adapters (M5a, ADR 0026). LiteLLM 1.108.8 has no Cloudflare or xAI image support, so the router
calls them directly. Keys go in headers only, never in URLs or logs. Each returns raw image bytes plus what
the provider reported about usage.

Errors are `MediaProviderError` with a code the router understands: `auth` (the key was refused), `quota` (the
free amount or the account limit is used up), `refused` (the provider's own safety filter), `bad_response`,
`unavailable` (network, 5xx, timeout).
"""

from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass, field
from typing import Any

import httpx

TIMEOUT = httpx.Timeout(120, connect=10)
MAX_IMAGE_BYTES = 20 * 1024 * 1024


class MediaProviderError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class Generated:
    images: list[bytes]
    usage: dict[str, Any] = field(default_factory=dict)  # e.g. {"neurons": 172.8} when the provider says


def _b64(data: Any, label: str) -> bytes:
    if not isinstance(data, str) or not data:
        raise MediaProviderError("bad_response", f"{label} returned no image")
    if data.startswith("data:"):
        data = data.split(",", 1)[-1]
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise MediaProviderError("bad_response", f"{label} returned an image that isn't base64") from None
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise MediaProviderError("bad_response", f"{label} returned an empty or oversized image")
    return raw


def _status_error(r: httpx.Response, label: str) -> MediaProviderError:
    text = r.text[:300]
    if r.status_code in (401, 403):
        return MediaProviderError("auth", f"{label} refused the key (HTTP {r.status_code})")
    if r.status_code == 429 or "allocation" in text.lower() or "quota" in text.lower():
        return MediaProviderError("quota", f"{label}: the free amount or rate limit is used up for now")
    if r.status_code == 400 and any(
        w in text.lower() for w in ("nsfw", "safety", "moderation", "content policy")
    ):
        return MediaProviderError("refused", f"{label}'s safety filter refused this prompt")
    if r.status_code >= 500:
        return MediaProviderError(
            "unavailable", f"{label} had a server error (HTTP {r.status_code}); try again"
        )
    return MediaProviderError("bad_response", f"{label} said HTTP {r.status_code}")


async def _post(client: httpx.AsyncClient, url: str, key: str, body: dict, label: str) -> httpx.Response:
    try:
        r = await client.post(url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
    except httpx.TimeoutException:
        raise MediaProviderError("unavailable", f"{label} didn't answer in time") from None
    except httpx.HTTPError as e:
        raise MediaProviderError("unavailable", f"couldn't reach {label} ({type(e).__name__})") from None
    if r.status_code >= 400:
        raise _status_error(r, label)
    return r


async def cloudflare(
    client: httpx.AsyncClient,
    base_url: str,
    key: str,
    model: str,
    prompt: str,
    count: int,
    steps: int,
    seed: int | None = None,
) -> Generated:
    """Workers AI `POST {base}/run/<model>`: one image per call, base64 JSON (`result.image`)."""
    images: list[bytes] = []
    usage: dict[str, Any] = {}
    for i in range(count):
        body: dict[str, Any] = {"prompt": prompt, "steps": steps}
        if seed is not None:
            body["seed"] = seed + i
        r = await _post(client, f"{base_url}/run/{model}", key, body, "Cloudflare")
        try:
            data = r.json()
        except ValueError:
            raise MediaProviderError(
                "bad_response", "Cloudflare returned something that isn't JSON"
            ) from None
        if not isinstance(data, dict) or data.get("success") is False:
            errs = data.get("errors") if isinstance(data, dict) else None
            msg = "; ".join(str(e.get("message")) for e in errs or [] if isinstance(e, dict))
            raise MediaProviderError("bad_response", f"Cloudflare: {msg or 'the request failed'}")
        result = data.get("result") or {}
        images.append(_b64(result.get("image"), "Cloudflare"))
        # Real usage when Cloudflare reports it (not documented for this model as of 2026-12-03).
        n = (result.get("usage") or {}).get("neurons") if isinstance(result.get("usage"), dict) else None
        if isinstance(n, (int, float)):
            usage["neurons"] = round(usage.get("neurons", 0) + float(n), 2)
    return Generated(images, usage)


async def xai(
    client: httpx.AsyncClient, base_url: str, key: str, model: str, prompt: str, count: int
) -> Generated:
    """xAI `POST {base}/images/generations` (OpenAI-style), base64 response."""
    body = {"model": model, "prompt": prompt, "n": count, "response_format": "b64_json"}
    r = await _post(client, f"{base_url}/images/generations", key, body, "xAI")
    try:
        data = r.json()
    except ValueError:
        raise MediaProviderError("bad_response", "xAI returned something that isn't JSON") from None
    rows = data.get("data") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise MediaProviderError("bad_response", "xAI returned no images")
    images = [_b64(row.get("b64_json") if isinstance(row, dict) else None, "xAI") for row in rows[:count]]
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    return Generated(images, dict(usage))
