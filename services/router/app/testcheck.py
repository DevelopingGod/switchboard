"""Switchboard runs the project's tests itself (M4.5b, ADR 0024): settings, suggestion, what a run means.

hostprobe runs the command (testrun.py: a throwaway copy, the sandbox with no network) and reports facts. This
module turns them into what the review says — "Agent said: “All tests pass” — Switchboard ran them: 1
failed of 3" — from `config/tests.yaml`. It never approves or rejects anything.

`projects.tests` (JSONB): {"command": "python3 -m unittest", "argv": [...], "network": false}
`jobs.tests` (JSONB): the latest run: {state, status, counts, claim, mismatch, cause, …} (see `interpret`).
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings

MAX_COMMAND = 400
SHELL_TOKENS = {"|", "||", "&&", "&", ";", ">", ">>", "<", "<<", "2>", "2>&1", "&>"}
SHELL_CHARS = re.compile(r"[`$|;&<>]")
STATUSES = ("passed", "failed", "no_tests", "timeout", "error", "not_run", "not_set")


class TestSettingsError(ValueError):
    pass


@dataclass(frozen=True)
class CountRule:
    id: str
    summary: re.Pattern | None
    items: re.Pattern | None
    total: re.Pattern | None


@dataclass(frozen=True)
class TestsConfig:
    timeout_s: int = 600
    max_copy_mb: int = 500
    link: tuple[str, ...] = ("node_modules", ".venv", "venv")
    dependency_files: tuple[str, ...] = ()
    detect: tuple[dict[str, Any], ...] = ()
    no_tests: tuple[re.Pattern, ...] = ()
    no_tests_exit_codes: tuple[int, ...] = (5,)
    counts: tuple[CountRule, ...] = ()
    words: dict[str, str] = field(default_factory=dict)
    mention: re.Pattern = re.compile(r"\btests?\b", re.I)
    claim_rules: tuple[tuple[str, tuple[re.Pattern, ...]], ...] = ()


_cfg: tuple[float, TestsConfig] | None = None


def _re(v: Any, where: str, flags: int = 0) -> re.Pattern:
    if not isinstance(v, str) or not v:
        raise ValueError(f"config/tests.yaml {where}: a regular expression is required")
    try:
        return re.compile(v, flags)
    except re.error as e:
        raise ValueError(f"config/tests.yaml {where}: {e}") from None


def parse(raw: Any) -> TestsConfig:
    if not isinstance(raw, dict):
        raise ValueError("config/tests.yaml: a mapping is required")
    run = raw.get("run") or {}

    def num(k: str, default: int, lo: int, hi: int) -> int:
        v = run.get(k, default)
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise ValueError(f"config/tests.yaml run.{k}: a whole number from {lo} to {hi}")
        return v

    def strs(v: Any, where: str) -> tuple[str, ...]:
        if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
            raise ValueError(f"config/tests.yaml {where}: a list of strings is required")
        return tuple(v)

    link = strs(run.get("link") or [], "run.link")
    for n in link:
        if not re.fullmatch(r"[A-Za-z0-9_.][A-Za-z0-9._-]{0,63}", n) or n in (".", ".."):
            raise ValueError(f"config/tests.yaml run.link: {n!r} must be a plain folder name")
    detect = raw.get("detect") or []
    if not isinstance(detect, list):
        raise ValueError("config/tests.yaml detect: a list of rules is required")
    for i, d in enumerate(detect):
        w = f"detect[{i}]"
        if not isinstance(d, dict) or not isinstance(d.get("command"), str) or not d.get("why"):
            raise ValueError(f"config/tests.yaml {w}: command and why are required")
        conds = [k for k in ("files", "json", "contains") if k in d]
        if len(conds) != 1:
            raise ValueError(f"config/tests.yaml {w}: exactly one of files, json, contains")
        check_command(d["command"])
    res = raw.get("result") or {}
    counts = []
    for i, c in enumerate(res.get("counts") or []):
        w = f"result.counts[{i}]"
        if not isinstance(c, dict) or not c.get("id"):
            raise ValueError(f"config/tests.yaml {w}: id is required")
        counts.append(
            CountRule(
                str(c["id"]),
                _re(c["summary"], f"{w}.summary", re.M) if c.get("summary") else None,
                _re(c["items"], f"{w}.items") if c.get("items") else None,
                _re(c["total"], f"{w}.total", re.M) if c.get("total") else None,
            )
        )
    words = res.get("words") or {}
    if not isinstance(words, dict) or not all(
        v in ("passed", "failed", "errors", "skipped", "total") for v in words.values()
    ):
        raise ValueError(
            "config/tests.yaml result.words: each word maps to passed/failed/errors/skipped/total"
        )
    cl = raw.get("claims") or {}
    rules = tuple(
        (k, tuple(_re(p, f"claims.{k}", re.I) for p in strs(cl.get(k) or [], f"claims.{k}")))
        for k in ("fail", "pass", "none", "added")
    )
    codes = res.get("no_tests_exit_codes", [5])
    if not isinstance(codes, list) or not all(isinstance(c, int) and not isinstance(c, bool) for c in codes):
        raise ValueError("config/tests.yaml result.no_tests_exit_codes: a list of exit codes")
    return TestsConfig(
        timeout_s=num("timeout_s", 600, 10, 3600),
        max_copy_mb=num("max_copy_mb", 500, 1, 20_000),
        link=link,
        dependency_files=strs(run.get("dependency_files") or [], "run.dependency_files"),
        detect=tuple(detect),
        no_tests=tuple(
            _re(p, "result.no_tests", re.M | re.I) for p in strs(res.get("no_tests") or [], "result.no_tests")
        ),
        no_tests_exit_codes=tuple(codes),
        counts=tuple(counts),
        words={str(k).lower(): v for k, v in words.items()},
        mention=_re(cl.get("mention") or r"\btests?\b", "claims.mention", re.I),
        claim_rules=rules,
    )


def config() -> TestsConfig:
    global _cfg
    path = Path(get_settings().config_dir) / "tests.yaml"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return TestsConfig()
    if _cfg and _cfg[0] == mtime:
        return _cfg[1]
    cfg = parse(yaml.safe_load(path.read_text()) or {})
    _cfg = (mtime, cfg)
    return cfg


# --- the project's command ----------------------------------------------------------------------------------
def check_command(command: str) -> list[str]:
    """The command as an argv (no shell). Raises TestSettingsError with a sentence that says what to do."""
    if not isinstance(command, str) or not command.strip():
        raise TestSettingsError("Enter the command that runs the project's tests, like `npm test`")
    if len(command) > MAX_COMMAND or "\n" in command or "\0" in command:
        raise TestSettingsError("The test command must be one line, up to 400 characters")
    try:
        argv = shlex.split(command)
    except ValueError:
        raise TestSettingsError("The test command has an unclosed quote") from None
    if not argv or len(argv) > 32:
        raise TestSettingsError("The test command must be 1 to 32 words")
    if any(a in SHELL_TOKENS for a in argv) or any(SHELL_CHARS.search(a) for a in argv):
        raise TestSettingsError(
            "Use one command, without pipes, `&&`, `;`, `$` or redirects (it runs without a shell). Put "
            "more steps in a script, or in package.json's test script"
        )
    return argv


def settings_json(project: Any) -> dict[str, Any]:
    t = project.tests or {}
    return {"command": t.get("command"), "network": bool(t.get("network"))}


def update(project: Any, body: dict[str, Any]) -> dict[str, Any]:
    """{command: str | null, network: bool}. A null or empty command turns Switchboard's runs off."""
    cur = dict(project.tests or {})
    if "command" in body:
        cmd = body["command"]
        if cmd is None or (isinstance(cmd, str) and not cmd.strip()):
            cur.pop("command", None)
            cur.pop("argv", None)
        else:
            cur["argv"] = check_command(cmd)
            cur["command"] = " ".join(shlex.quote(a) for a in cur["argv"])
    if "network" in body:
        if not isinstance(body["network"], bool):
            raise TestSettingsError("network is true or false")
        cur["network"] = body["network"]
    project.tests = cur or None
    return settings_json(project)


def suggest(
    listed: list[str], files: dict[str, str], cfg: TestsConfig | None = None
) -> dict[str, Any] | None:
    """The first `detect` rule that holds, from the project's tracked file list and a few files' text."""
    from app.packs.service import glob_match  # the same globs hostprobe uses

    cfg = cfg or config()
    for d in cfg.detect:
        ok = False
        if "files" in d:
            ok = bool(glob_match(listed, list(d["files"])))
        elif "json" in d:
            j = d["json"]
            try:
                v: Any = json.loads(files.get(j["file"]) or "")
                for k in str(j["key"]).split("."):
                    v = v.get(k) if isinstance(v, dict) else None
            except (ValueError, AttributeError):
                v = None
            ok = isinstance(v, str) and bool(v.strip()) and not (j.get("unless") and j["unless"] in v)
        elif "contains" in d:
            c = d["contains"]
            ok = c["text"] in (files.get(c["file"]) or "")
        if ok:
            return {"command": d["command"], "why": d["why"]}
    return None


def suggest_patterns(cfg: TestsConfig | None = None) -> tuple[list[str], list[str]]:
    """(globs to list, files to read) for `suggest`."""
    cfg = cfg or config()
    globs: list[str] = []
    reads: list[str] = []
    for d in cfg.detect:
        if "files" in d:
            globs += list(d["files"])
        elif "json" in d:
            globs.append(d["json"]["file"])
            reads.append(d["json"]["file"])
        elif "contains" in d:
            globs.append(d["contains"]["file"])
            reads.append(d["contains"]["file"])
    return list(dict.fromkeys(globs)), list(dict.fromkeys(reads))


# --- what the agent said --------------------------------------------------------------------------------
QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'})
QUOTED = re.compile(r'"[^"\n]{0,200}"')
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


def claim(text: str | None, cfg: TestsConfig | None = None) -> dict[str, Any] | None:
    """The agent's own sentences about tests and what they claim: {says: pass|fail|none|added, quote}.
    None when it said nothing about tests."""
    if not text:
        return None
    cfg = cfg or config()
    text = text.translate(QUOTES)  # couldn’t -> couldn't, so the patterns stay plain ASCII
    sentences = [s.strip(" -*#>\t") for s in SENTENCE.split(text) if s and cfg.mention.search(s)]
    if not sentences:
        return None
    quote = " ".join(sentences)[:400]
    said = [QUOTED.sub(" ", s) for s in sentences]  # what it quotes isn't what it claims
    for kind, pats in cfg.claim_rules:
        if any(p.search(s) for s in said for p in pats):
            return {"says": kind, "quote": quote}
    return {"says": "mentioned", "quote": quote}


def pick_claim(runs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The claim the review quotes, from every run of the job (`run_finished` events, oldest first, each with
    `claim`, `step`, `step_label`, `reports_tests`): the newest claim from a step that reports tests (apply),
    else the newest claim at all. Archive saying nothing never hides what apply said."""
    with_claim = [r for r in runs if r.get("claim")]
    preferred = [r for r in with_claim if r.get("reports_tests")]
    src = (preferred or with_claim or [None])[-1]
    if src is None:
        return None
    return {**src["claim"], "step": src.get("step"), "step_label": src.get("step_label")}


# --- what Switchboard's run means -------------------------------------------------------------------------
def counts(output: str, cfg: TestsConfig | None = None) -> dict[str, int] | None:
    cfg = cfg or config()
    for rule in cfg.counts:
        out: dict[str, int] = {}
        if rule.summary is not None:
            found = list(rule.summary.finditer(output))
            if not found:
                continue
            m = found[-1]
            body = m.group(1) if m.groups() and m.group(1) is not None else m.group(0)
            if rule.items is not None:
                for it in rule.items.finditer(body):
                    w = cfg.words.get(it.group("word").lower())
                    if w:
                        out[w] = out.get(w, 0) + int(it.group("n"))
        if rule.total is not None:
            t = list(rule.total.finditer(output))
            if t:
                out["total"] = int(t[-1].group("n"))
            elif rule.summary is None:
                continue
        if not out and rule.total is None:
            continue
        if "total" not in out:
            out["total"] = sum(out.get(k, 0) for k in ("passed", "failed", "errors", "skipped"))
        if "passed" not in out and "total" in out:
            out["passed"] = max(0, out["total"] - sum(out.get(k, 0) for k in ("failed", "errors", "skipped")))
        out["runner"] = rule.id  # type: ignore[assignment]
        return out
    return None


def interpret(facts: dict[str, Any], claimed: dict[str, Any] | None, cfg: TestsConfig | None = None) -> dict:
    """hostprobe's facts + the agent's claim -> what the review shows. Never a verdict on the job itself."""
    cfg = cfg or config()
    out = facts.get("output") or ""
    code = facts.get("exit_code")
    c = counts(out, cfg)
    if facts.get("not_run"):
        status = "not_run"
    elif facts.get("timed_out"):
        status = "timeout"
    elif code in cfg.no_tests_exit_codes or (
        any(p.search(out) for p in cfg.no_tests) and not (c and c.get("total"))
    ):
        status = "no_tests"
    elif code == 0:
        status = "passed"
    elif code is None:
        status = "error"
    else:
        status = "failed"
    if status == "no_tests":
        c = {"total": 0, "passed": 0, "runner": (c or {}).get("runner")}  # type: ignore[dict-item]
    cause = None
    if status in ("failed", "error", "no_tests"):
        if facts.get("ro_writes"):
            cause = "read_only_deps"
        elif facts.get("deps_changed"):
            cause = "deps_changed"
    says = (claimed or {}).get("says")
    mismatch = cause is None and (
        (says == "pass" and status in ("failed", "no_tests", "timeout", "error"))
        or (says == "added" and status == "no_tests")
    )
    return {
        "state": "done",
        "status": status,
        "exit_code": code,
        "counts": c,
        "claim": claimed,
        "mismatch": mismatch,
        "cause": cause,
        "deps_changed": facts.get("deps_changed") or [],
        "ro_writes": facts.get("ro_writes") or [],
        "deps": facts.get("deps") or [],
        "isolation": facts.get("isolation") or "none",
        "isolation_reason": facts.get("isolation_reason"),
        "network": bool(facts.get("network")),
        "not_run": facts.get("not_run"),
        "command": " ".join(shlex.quote(a) for a in facts.get("argv") or []),
        "duration_ms": facts.get("duration_ms"),
        "output": out[-8000:],
    }
