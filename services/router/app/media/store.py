"""Where Studio images live (M5a, ADR 0026), next to attachments in the data folder (0700 dirs, 0600 files):

    <data_dir>/media/items/<sha256>.<png|jpg|webp>       the image, as the model made it
    <data_dir>/media/items/<sha256>.thumb.webp           a 320 px thumbnail for the gallery
    <data_dir>/media/incoming/<run id>/<n>.png           local runs (hostprobe writes, the router collects)

Files are content-addressed: two identical images share one file, removed with the last row that uses it.
"""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.attachments.store import write
from app.config import get_settings

THUMB_PX = 320
EXT = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "WEBP": ("webp", "image/webp")}
MAX_PIXELS = 4096 * 4096


@dataclass
class Stored:
    sha256: str
    mime: str
    ext: str
    width: int
    height: int
    bytes: int


def root() -> Path:
    return get_settings().data_dir / "media"


def items_dir() -> Path:
    return root() / "items"


def incoming_dir() -> Path:
    return root() / "incoming"


def _check_sha(sha256: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("bad content hash")
    return sha256


def file_path(sha256: str, ext: str) -> Path:
    if ext not in {"png", "jpg", "webp"}:
        raise ValueError("bad extension")
    return items_dir() / f"{_check_sha(sha256)}.{ext}"


def thumb_path(sha256: str) -> Path:
    return items_dir() / f"{_check_sha(sha256)}.thumb.webp"


def save(data: bytes) -> Stored:
    """Check that `data` is a real PNG/JPEG/WebP image; store it and its thumbnail. ValueError if not."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format or ""
            if fmt not in EXT:
                raise ValueError(f"unexpected image format {fmt or 'unknown'}")
            w, h = img.size
            if w * h > MAX_PIXELS:
                raise ValueError("image too large")
            img.load()
            thumb = img.convert("RGB")
            thumb.thumbnail((THUMB_PX, THUMB_PX), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            thumb.save(buf, "WEBP", quality=80, method=4)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError(f"not a readable image ({type(e).__name__})") from None
    sha = hashlib.sha256(data).hexdigest()
    ext, mime = EXT[fmt]
    dest = file_path(sha, ext)
    if not dest.exists():
        write(dest, data)
    if not thumb_path(sha).exists():
        write(thumb_path(sha), buf.getvalue())
    return Stored(sha, mime, ext, w, h, len(data))


def remove(sha256: str, ext: str) -> None:
    file_path(sha256, ext).unlink(missing_ok=True)
    thumb_path(sha256).unlink(missing_ok=True)


def ext_for(mime: str) -> str:
    return {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(mime, "png")


def usage_bytes() -> int:
    d = items_dir()
    return sum(p.stat().st_size for p in d.iterdir() if p.is_file()) if d.is_dir() else 0
