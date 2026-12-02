"use client";

import * as React from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, CircleDashed, FlaskConical, Loader2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/kit/Toast";
import { rerunJobTests } from "@/app/jobs/actions";
import type { JobTests, JobView } from "@/lib/router-types";
import { cn } from "@/lib/cn";
import { tTests } from "@/i18n/tests";

/**
 * M4.5b (ADR 0024): Switchboard's own run of the project's tests, next to what the agent said. A mismatch
 * gets a warning border, an icon and a sentence (never colour alone). It informs; you still decide.
 */
export function TestResult({ job, canRerun, onJob }: { job: JobView; canRerun: boolean; onJob?: (j: JobView) => void }) {
  const t = job.tests as JobTests;
  const { push } = useToast();
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const ids = React.useId();
  const running = t.state === "running" || t.state === "queued";
  const status = t.status ?? "not_run";
  const again = async () => {
    setBusy(true);
    setError(null);
    const r = await rerunJobTests(job.id);
    setBusy(false);
    if (!r.ok) return setError(r.error);
    onJob?.(r.data);
    push({ tone: "info", title: tTests("review.againStarted") });
  };
  const c = t.counts;
  const countText = c && c.total ? (c.failed || c.errors ? tTests("review.counts", { failed: (c.failed ?? 0) + (c.errors ?? 0), passed: c.passed ?? 0, total: c.total }) : tTests("review.countsPassed", { passed: c.passed ?? 0, total: c.total })) : null;
  const Icon = running ? Loader2 : status === "passed" ? CheckCircle2 : status === "not_set" || status === "not_run" ? CircleDashed : XCircle;
  const tone = status === "passed" ? "text-ok" : status === "not_set" || status === "not_run" ? "text-ink-muted" : "text-err";
  const claim = t.claim;
  const network = t.network ? tTests("review.networkOn") : tTests("review.networkOff");

  return (
    <section aria-labelledby={`${ids}-h`} data-testid="test-result" className={cn("grid gap-2 rounded-control border p-3 text-sm", t.mismatch ? "border-warn bg-warn/5" : "border-hairline")}>
      <h3 id={`${ids}-h`} className="flex items-center gap-1.5 font-semibold">
        <FlaskConical aria-hidden className="size-4 text-ink-muted" /> {tTests("review.title")}
      </h3>
      {running ? (
        <p className="flex items-center gap-1.5 text-ink-muted" role="status">
          <Loader2 aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />
          {t.state === "queued" ? tTests("review.queued") : tTests("review.running", { command: t.command ?? "" })}
        </p>
      ) : status === "not_set" ? (
        <p>
          {tTests("review.notSet")}{" "}
          <Link href="/settings/projects" className="font-semibold text-accent-strong underline underline-offset-2">
            {tTests("review.setOne")}
          </Link>
        </p>
      ) : (
        <dl className="grid gap-2">
          <div className="grid gap-0.5">
            <dt className="text-ink-muted">{claim ? (claim.step_label ? tTests("review.agentSaid", { step: claim.step_label }) : tTests("review.agentSaidNoStep")) : tTests("review.agentSaidNoStep")}</dt>
            <dd>{claim ? <q className="italic">{claim.quote}</q> : <span className="text-ink-muted">{tTests("review.noClaim")}</span>}</dd>
          </div>
          <div className="grid gap-0.5">
            <dt className="text-ink-muted">{tTests("review.ran", { command: t.command ?? "" })}</dt>
            <dd className={cn("flex flex-wrap items-center gap-1.5 font-semibold", tone)}>
              <Icon aria-hidden className="size-4" />
              {tTests(`review.status.${status}`)}
              {countText && <span className="font-normal text-ink">{" · "}{countText}</span>}
              {t.duration_ms != null && <span className="font-normal text-ink-muted tabular-nums">{" · "}{tTests("review.duration", { s: Math.max(1, Math.round(t.duration_ms / 1000)) })}</span>}
            </dd>
          </div>
        </dl>
      )}
      {!running && t.mismatch && (
        <p className="flex items-start gap-1.5 font-semibold text-warn">
          <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span className="text-ink">{tTests("review.mismatch")}</span>
        </p>
      )}
      {!running && t.cause === "deps_changed" && <p className="text-ink">{tTests("review.depsChanged", { files: (t.deps_changed ?? []).join(", ") })}</p>}
      {!running && t.cause === "read_only_deps" && <p className="text-ink">{tTests("review.readOnly", { folders: (t.ro_writes ?? []).join(", ") })}</p>}
      {!running && t.not_run && <p className="text-ink">{t.not_run}</p>}
      {!running && status !== "not_set" && t.isolation && ["sandbox", "network-only", "none"].includes(t.isolation) && (
        <p className="text-[0.8125rem] text-ink-muted">{tTests(`review.isolation.${t.isolation}`, { network, reason: t.isolation_reason ?? "" })}</p>
      )}
      {!running && t.output && (
        <details className="group">
          <summary className="w-fit cursor-pointer text-[0.8125rem] font-semibold text-accent-strong underline underline-offset-2">{tTests("review.output")}</summary>
          <pre className="mt-2 max-h-64 overflow-auto rounded-control bg-glass-strong p-2 font-mono text-[0.75rem] break-words whitespace-pre-wrap">{t.output}</pre>
        </details>
      )}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {canRerun && !running && status !== "not_set" && (
          <Button type="button" size="sm" variant="glass" loading={busy} onClick={again}>
            {tTests("review.again")}
          </Button>
        )}
        <p className="text-[0.8125rem] text-ink-muted">{tTests("review.never")}</p>
      </div>
      {error && (
        <p role="alert" className="text-err">
          {error}
        </p>
      )}
    </section>
  );
}
