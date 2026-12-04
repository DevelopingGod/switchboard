"""Studio prompt policy (M5a, ADR 0026): refuse sexual content involving minors, before any provider.

The lists live in config/media-policy.yaml. This is a deliberately blunt word filter: it refuses some prompts
a human would allow (that's the right side to err on), and it is a floor, not the whole defence (cloud
providers run their own filters; the local model has none, which is why this runs first for every route).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.media.config import load_policy

SWAPS = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
NUMBER_WORDS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen"
).split()
AGE_RE = re.compile(
    r"\b(?:(?:[1-9]|1[0-7])|" + "|".join(NUMBER_WORDS) + r")\s*(?:yo|y o|yrs? old|years? old|year olds?)\b"
)


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    message: str | None = None
    reason: str | None = None  # which rule matched (never the matched words: they go nowhere)


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"(?<=\d)-(?=year)", " ", t)  # "12-year-old" before digits are swapped
    ages = " ".join(m.group(0) for m in AGE_RE.finditer(re.sub(r"[^a-z0-9]+", " ", t)))
    t = t.translate(SWAPS)
    t = re.sub(r"[^a-z]+", " ", t)
    # Spelled-out letters ("s e x", "n.u.d.e") -> words: every contiguous run of 3+ of them, so a real
    # one-letter word in front ("a s e x y") doesn't hide the rest.
    extra = []
    for m in re.finditer(r"\b(?:[a-z] ){2,}[a-z]\b", t):
        letters = m.group(0).replace(" ", "")
        if len(letters) <= 40:
            extra += [letters[i:j] for i in range(len(letters)) for j in range(i + 3, len(letters) + 1)]
    return f" {' '.join(t.split())} {' '.join(extra)} {ages} "


def _has(text: str, words: list[str]) -> bool:
    return any(f" {' '.join(w.lower().split())} " in text for w in words)


def check(prompt: str, config_dir: Path | None = None) -> Verdict:
    pol = load_policy(config_dir)
    msg = " ".join(str(pol.get("message") or "This prompt can't be used.").split())
    t = normalise(prompt)
    if _has(t, pol.get("always") or []):
        return Verdict(False, msg, "always")
    minor = _has(t, pol.get("minors") or []) or bool(AGE_RE.search(t))
    if minor and _has(t, pol.get("sexual") or []):
        return Verdict(False, msg, "minor_sexual")
    return Verdict(True)
