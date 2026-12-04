"""Router DB tables (SPEC §9, §6.4). Schema changes go through Alembic (alembic/versions)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB}


class Connection(Base):
    """One row per provider in config/providers.yaml. Never holds secrets (SPEC §9)."""

    __tablename__ = "connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(16))  # cli | api_key | local
    # api_key: no_key | connected | error ; local: connected | error ; cli: unknown | ...
    status: Mapped[str] = mapped_column(String(32), default="no_key")
    last_checked: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    meta_json: Mapped[dict[str, Any]] = mapped_column(default=dict)


class ProviderSecret(Base):
    """Fernet-encrypted provider API key (SWITCHBOARD_SECRET_KEY). Never returned by the API."""

    __tablename__ = "provider_secrets"

    provider: Mapped[str] = mapped_column(String(64), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    last4: Mapped[str] = mapped_column(String(4))
    source: Mapped[str] = mapped_column(String(16), default="api")  # api | env-import
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SystemMeta(Base):
    """Key/value facts about this install (e.g. secret-key fingerprints checked by doctor.sh)."""

    __tablename__ = "system_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ModelCatalog(Base):
    __tablename__ = "model_catalog"
    __table_args__ = (UniqueConstraint("provider", "model_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(64), index=True)
    model_id: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str | None] = mapped_column(String(255))
    tags_json: Mapped[list[Any]] = mapped_column(default=list)
    tag_source: Mapped[str] = mapped_column(String(16), default="untagged")  # curated | metadata | untagged
    context: Mapped[int | None] = mapped_column(Integer)
    max_output: Mapped[int | None] = mapped_column(Integer)
    prices_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    free: Mapped[bool] = mapped_column(Boolean, default=False)
    privacy: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="available")  # available | deprecated | missing
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    meta_json: Mapped[dict[str, Any]] = mapped_column(default=dict)


class ModelStats(Base):
    """Per model + task type (SPEC §6.4). M1a fills task_type="test" from POST /models/test."""

    __tablename__ = "model_stats"
    __table_args__ = (UniqueConstraint("model_id", "task_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_catalog.id", ondelete="CASCADE"))
    task_type: Mapped[str] = mapped_column(String(32))
    samples: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    p50_ms: Mapped[int | None] = mapped_column(Integer)
    p95_ms: Mapped[int | None] = mapped_column(Integer)
    error_rate: Mapped[float] = mapped_column(Float, default=0.0)
    thumbs_up: Mapped[int] = mapped_column(Integer, default=0)
    thumbs_down: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float | None] = mapped_column(Float)
    recent_ms: Mapped[list[Any]] = mapped_column(default=list)  # last 50 latencies for p50/p95
    last_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Thread(Base):
    """A chat thread (M2). `private` is sticky: once set, every request in it stays local."""

    __tablename__ = "threads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(120), default="")
    title_source: Mapped[str] = mapped_column(String(16), default="none")  # none | words | local | user
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # M3a: why the thread is private: user (toggle) | slash (/private) | auto (looked sensitive; the
    # person may override) | secret (a pasted secret; never overridable). None when not private.
    private_source: Mapped[str | None] = mapped_column(String(16))
    # M3a long threads: {text, upto_message_id, covers, model, created_at} (app/chat/summary.py)
    summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Message(Base):
    """One chat message. Reasoning/thinking text is never stored (only the answer)."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    thread_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("threads.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    content: Mapped[str] = mapped_column(Text, default="")
    # user: done ; assistant: streaming | done | stopped | error | notice | blocked
    status: Mapped[str] = mapped_column(String(16), default="done")
    request_id: Mapped[int | None] = mapped_column(ForeignKey("requests.id", ondelete="SET NULL"))
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    feedback: Mapped[int | None] = mapped_column(SmallInteger)  # 1 | -1 | null
    meta_json: Mapped[dict[str, Any]] = mapped_column(default=dict)  # route summary for the chip
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Request(Base):
    """Every routed request (SPEC §9, §13.5): rule, target, fallbacks tried and why, latency."""

    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(Integer)
    # chat | media | job; M2.5: aux (a title or summary) | test (a model test), for the Activity log only
    kind: Mapped[str] = mapped_column(String(16))
    prompt_hash: Mapped[str | None] = mapped_column(String(64))
    rule_id: Mapped[str | None] = mapped_column(String(64))
    target: Mapped[str | None] = mapped_column(String(255))
    fallbacks_tried_json: Mapped[list[Any]] = mapped_column(default=list)
    temperature: Mapped[float | None] = mapped_column(Float)
    autonomy: Mapped[int | None] = mapped_column(Integer)
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str | None] = mapped_column(String(32))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # M2
    thread_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("threads.id", ondelete="SET NULL")
    )
    intent: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(255))  # deployment that served it
    model_catalog_id: Mapped[int | None] = mapped_column(ForeignKey("model_catalog.id", ondelete="SET NULL"))
    ttft_ms: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    decision_json: Mapped[dict[str, Any]] = mapped_column(default=dict)
    # M2.5: the LiteLLM call id of an aux/test call (its cost row arrives from the spend-log ingester)
    call_id: Mapped[str | None] = mapped_column(String(80))


class Cost(Base):
    """One row per billable event (SPEC §9). `cost_usd` is what counts toward caps: free-tier calls
    are $0 there and keep the provider's list price in `list_price_usd`."""

    __tablename__ = "costs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("requests.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(String(16))  # litellm | paperclip | router
    provider: Mapped[str | None] = mapped_column(String(64))
    model: Mapped[str | None] = mapped_column(String(255))
    tokens_in: Mapped[int | None] = mapped_column(Integer)
    tokens_out: Mapped[int | None] = mapped_column(Integer)
    units: Mapped[float | None] = mapped_column(Float)
    cost_usd: Mapped[float | None] = mapped_column(Numeric(12, 6))
    list_price_usd: Mapped[float | None] = mapped_column(Numeric(12, 6))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # M4a: the source's own id for this event (e.g. "paperclip-run:<uuid>"), so ingesting twice is a no-op,
    # and the request tag ("switchboard-demo") so Metrics (M6) can exclude demo traffic.
    external_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    tag: Mapped[str | None] = mapped_column(String(64))
    # M6: chat | media | job | aux (titles, summaries) | test (model tests) | external (other LiteLLM clients)
    kind: Mapped[str | None] = mapped_column(String(16))
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), index=True)
    # M4.5a (ADR 0019): cached input tokens (cache reads + writes), when the source reports them. Tokens of a
    # job = tokens_in + tokens_cached + tokens_out (one definition for Metrics and graphify's measuring).
    tokens_cached: Mapped[int | None] = mapped_column(Integer)


class QuotaUsage(Base):
    """Requests and tokens per provider/model per minute or day bucket (M3a quota guard)."""

    __tablename__ = "quota_usage"
    __table_args__ = (
        UniqueConstraint("provider", "scope_key", "window", "window_start", name="uq_quota_bucket"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    provider: Mapped[str] = mapped_column(String(64))
    scope_key: Mapped[str] = mapped_column(String(255))  # model id, or "*" for a provider-wide limit
    window: Mapped[str] = mapped_column(String(1))  # m | d
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    requests: Mapped[int] = mapped_column(Integer, default=0)
    tokens: Mapped[int] = mapped_column(Integer, default=0)


class CooldownRow(Base):
    """A target skipped after a 429/timeout/credit error, kept across restarts (M3a)."""

    __tablename__ = "cooldowns"

    target: Mapped[str] = mapped_column(String(255), primary_key=True)
    provider: Mapped[str | None] = mapped_column(String(64))
    code: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(Text)
    until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class QuotaHeaders(Base):
    """Latest provider rate-limit headers per provider/model (x-ratelimit-*), M3a."""

    __tablename__ = "quota_headers"

    provider: Mapped[str] = mapped_column(String(64), primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(255), primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RulesVersion(Base):
    """Rules UI (M3b, ADR 0004): append-only history of override documents layered over rules.yaml.
    The current version is the newest row; a rollback is a new row that copies an older one, so history
    is never rewritten. `overrides` is the whole document (not a patch against the previous version)."""

    __tablename__ = "rules_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source: Mapped[str] = mapped_column(String(16), default="edit")  # edit | rollback | reset
    note: Mapped[str | None] = mapped_column(String(200))
    rolled_back_to: Mapped[int | None] = mapped_column(Integer)
    base_sha: Mapped[str] = mapped_column(String(64), default="")  # sha256 of rules.yaml when saved
    overrides: Mapped[dict[str, Any]] = mapped_column(default=dict)


class Project(Base):
    """A folder agents may work in (M4a allowlist, SPEC §13.4). Jobs refuse any folder not listed here."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    path: Mapped[str] = mapped_column(Text, unique=True)  # the git work tree's top (realpath, on the host)
    slug: Mapped[str] = mapped_column(String(80), unique=True)  # worktree folder name
    head_branch: Mapped[str | None] = mapped_column(String(255))  # at the last inspection
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )  # off the allowlist; jobs kept
    accounts: Mapped[dict[str, str] | None] = mapped_column(JSONB)  # M6.5: {cli: account} for this project
    # M4.5a (ADRs 0018/0019): per-project pack settings and graphify's measuring state (app/packs/service.py)
    packs: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # M4.5a-2 (ADR 0020): everything for this project stays on this machine. A real column, not a key in
    # `packs`: it gates every job path and must be impossible to mistype. Off by default.
    private: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # M4.5b (ADR 0024): the test command Switchboard runs after a job's last run (app/testcheck.py)
    tests: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class Job(Base):
    """An agent job (M4a, ADR 0007). Switchboard owns the state machine; Paperclip runs each phase.

    status: queued | running | needs_approval | done | failed | stopped. `gate` says what needs approval
    (plan | diff | result). Every change is also appended to `job_events` (traceability, SPEC §13.5)."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("requests.id", ondelete="SET NULL"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="RESTRICT"))
    title: Mapped[str] = mapped_column(String(240))
    prompt: Mapped[str] = mapped_column(Text)  # secrets masked
    agent: Mapped[str] = mapped_column(String(64))
    agent_chain: Mapped[list[Any]] = mapped_column(default=list)
    autonomy: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    phase: Mapped[str | None] = mapped_column(String(16))  # read_only | edit | full (the current or last run)
    run_index: Mapped[int] = mapped_column(SmallInteger, default=0)  # position in the level's runs
    gate: Mapped[str | None] = mapped_column(String(16))  # plan | diff | result
    paperclip_issue_id: Mapped[str | None] = mapped_column(String(64))
    paperclip_agent_id: Mapped[str | None] = mapped_column(String(64))
    paperclip_approval_id: Mapped[str | None] = mapped_column(String(64))
    current_run_id: Mapped[str | None] = mapped_column(String(64))
    log_offset: Mapped[int] = mapped_column(BigInteger, default=0)  # how far the current run's log was read
    worktree_path: Mapped[str | None] = mapped_column(Text)
    branch: Mapped[str | None] = mapped_column(String(255))
    base_sha: Mapped[str | None] = mapped_column(String(64))
    worktree_removed: Mapped[bool] = mapped_column(Boolean, default=False)
    budget_list_usd: Mapped[float] = mapped_column(Numeric(10, 4))
    list_price_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0)
    cost_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0)
    cost_reported: Mapped[bool] = mapped_column(Boolean, default=True)
    turns: Mapped[int] = mapped_column(Integer, default=0)
    plan_text: Mapped[str | None] = mapped_column(Text)
    result_text: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    tag: Mapped[str | None] = mapped_column(String(64))
    # M6.5 (ADR 0013/0014): the CLI account (fixed at create: never switched to another account of the same
    # CLI), the routing rule (light vs heavy work), waiting for a usage-window reset, paid overflow.
    account: Mapped[str | None] = mapped_column(String(32))
    rule_id: Mapped[str | None] = mapped_column(String(64))
    resume_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt: Mapped[int] = mapped_column(SmallInteger, default=0)  # re-runs of the same phase after a limit
    waits: Mapped[int] = mapped_column(SmallInteger, default=0)
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
    paid_budget_usd: Mapped[float | None] = mapped_column(Numeric(10, 4))
    # M4.5a: a pack workflow ("openspec.change": one run per step, a review after each) and what the job's
    # packs did (set up, graph used or a control, setup edits); see app/packs/service.py.
    flow: Mapped[str | None] = mapped_column(String(64))
    packs: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # M4.5b: Switchboard's own test run (app/testcheck.py) and, for a workflow, who took each step and why
    tests: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    phases: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class JobEvent(Base):
    """Append-only job timeline: state changes, runs, approvals (who, decision, note), fallbacks, costs."""

    __tablename__ = "job_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    data: Mapped[dict[str, Any]] = mapped_column(default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AgentProfile(Base):
    """The fleet overlay (M4b, ADR 0009): a hired agent built on an agents.yaml template, or your edits to a
    built-in one (`builtin`, same id). Merged onto config/agents.yaml by `app.agents`; deleting a hired agent
    sets `deleted_at` so its jobs and costs keep a name."""

    __tablename__ = "agent_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    template: Mapped[str] = mapped_column(String(64))
    builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    label: Mapped[str | None] = mapped_column(String(80))
    role: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(String(120))
    default_autonomy: Mapped[int | None] = mapped_column(SmallInteger)
    monthly_list_usd: Mapped[float | None] = mapped_column(Numeric(10, 2))
    allowed_project_ids: Mapped[list[int] | None] = mapped_column(JSONB)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    account: Mapped[str | None] = mapped_column(String(32))  # M6.5: the CLI account it uses (None = default)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CliAccount(Base):
    """A named account of a subscription CLI (M6.5, ADR 0013). Its folder is on the host
    (~/.switchboard/accounts/<cli>/<name>) and only the vendor CLI writes in it; "default" is never stored."""

    __tablename__ = "cli_accounts"
    __table_args__ = (UniqueConstraint("cli", "name", name="uq_cli_accounts_cli_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cli: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(32))
    label: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UsageWindow(Base):
    """The latest reading of one usage window (M6.5, ADR 0014): one row per (cli, account, window)."""

    __tablename__ = "usage_windows"

    cli: Mapped[str] = mapped_column(String(16), primary_key=True)
    account: Mapped[str] = mapped_column(String(32), primary_key=True)
    window: Mapped[str] = mapped_column(String(32), primary_key=True)
    used: Mapped[float | None] = mapped_column(Float)
    resets_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    limited: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(16))  # reported | estimate
    capacity: Mapped[float | None] = mapped_column(Float)
    hours: Mapped[float | None] = mapped_column(Float)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MetricsBucket(Base):
    """One 15-minute bucket per dimension set (M6, ADR 0012), recomputed from the raw tables by
    app.metrics.rollup whenever the bucket is marked dirty. '' / 0 = no value for a dimension."""

    __tablename__ = "metrics_15m"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    provider: Mapped[str] = mapped_column(String(64), default="")
    model: Mapped[str] = mapped_column(String(255), default="")
    agent: Mapped[str] = mapped_column(String(64), default="")
    rule_id: Mapped[str] = mapped_column(String(64), default="")
    intent: Mapped[str] = mapped_column(String(32), default="")
    project_id: Mapped[int] = mapped_column(Integer, default=0)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
    requests: Mapped[int] = mapped_column(Integer, default=0)
    ok: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    rate_limited: Mapped[int] = mapped_column(Integer, default=0)
    timeouts: Mapped[int] = mapped_column(Integer, default=0)
    fallbacks: Mapped[int] = mapped_column(Integer, default=0)
    tokens_in: Mapped[int] = mapped_column(BigInteger, default=0)
    tokens_out: Mapped[int] = mapped_column(BigInteger, default=0)
    cost_usd: Mapped[float] = mapped_column(Numeric(14, 6), default=0)
    list_price_usd: Mapped[float] = mapped_column(Numeric(14, 6), default=0)
    unpriced: Mapped[int] = mapped_column(Integer, default=0)
    jobs_done: Mapped[int] = mapped_column(Integer, default=0)
    jobs_failed: Mapped[int] = mapped_column(Integer, default=0)
    thumbs_up: Mapped[int] = mapped_column(Integer, default=0)
    thumbs_down: Mapped[int] = mapped_column(Integer, default=0)
    lat_hist: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    ttft_hist: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)


class MetricsDirty(Base):
    """Buckets waiting for the rollup: an append-only log filled by triggers (migration 0009)."""

    __tablename__ = "metrics_dirty"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Attachment(Base):
    """A file attached to a chat message or a job (M2.5, ADR 0016). The bytes live on disk
    (app/attachments/store.py), never in the DB. `status`: staged (uploaded, not sent) | bound."""

    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("threads.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="staged")
    sha256: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(16))  # image | pdf | text
    mime: Mapped[str] = mapped_column(String(64))
    bytes: Mapped[int] = mapped_column(BigInteger)
    code: Mapped[bool] = mapped_column(Boolean, default=False)
    pages: Mapped[int | None] = mapped_column(Integer)
    pages_read: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    text_chars: Mapped[int] = mapped_column(Integer, default=0)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    secret_kinds: Mapped[list[Any]] = mapped_column(default=list)
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PackInstall(Base):
    """Every pack store action (M4.5a, ADR 0018): install, rollback, uninstall, with the plan the owner
    read."""

    __tablename__ = "pack_installs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    pack: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(16))  # install | rollback | uninstall
    status: Mapped[str] = mapped_column(String(16))  # running | ok | failed
    summary_json: Mapped[dict[str, Any]] = mapped_column(default=dict)  # source, hash, deps, commands, writes
    log_tail: Mapped[str | None] = mapped_column(Text)
    hostprobe_job: Mapped[str | None] = mapped_column(String(32))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MediaItem(Base):
    """One generated image (M5a, ADR 0026). The bytes live in the data folder (app/media/store.py), never in
    the DB. `batch` groups one Generate's images; `cost_usd` is this image's share of the request's cost."""

    __tablename__ = "media_items"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("requests.id", ondelete="SET NULL"))
    batch: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(16), default="image")
    prompt: Mapped[str] = mapped_column(Text)
    private: Mapped[bool] = mapped_column(Boolean, default=False)
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(128))
    aspect: Mapped[str | None] = mapped_column(String(8))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    seed: Mapped[int | None] = mapped_column(BigInteger)
    steps: Mapped[int | None] = mapped_column(Integer)
    mime: Mapped[str] = mapped_column(String(32))
    bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    cost_usd: Mapped[float] = mapped_column(Numeric(12, 6), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
