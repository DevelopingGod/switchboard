"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { HelpCircle, LockOpen, RefreshCw, ShieldAlert, ShieldCheck, Wrench } from "lucide-react";
import { GlassPanel } from "@/components/kit/GlassPanel";
import { StatusBadge } from "@/components/kit/StatusBadge";
import { useToast } from "@/components/kit/Toast";
import { ErrorNote } from "@/components/kit/ErrorNote";
import { Button } from "@/components/ui/button";
import { cliCheck, testConnection } from "@/app/connections/actions";
import { pullModels, resyncModels, runRollups } from "@/app/status/actions";
import { sourceText, windowText } from "@/lib/subscription-format";
import { tSubs } from "@/i18n/subscriptions";
import { usePrefs } from "@/lib/prefs";
import type { ActionResult, ComponentsResponse, PaperclipNotes, SystemComponent } from "@/lib/router-types";
import { type StatusKey, statusStrings, tStatus } from "@/i18n/status";
import { tErr } from "@/i18n/errors";

type InAppFix = "resync" | "recheck_cli" | "retest" | "pull_models" | "rebuild_rollups";

const knownId = (id: string): id is keyof typeof statusStrings.name => id in statusStrings.name;

function label(c: SystemComponent): string {
  if (c.id === "rollups") return tSubs("status.rollups");
  if (c.id.startsWith("subscription:")) return tSubs("account.line", { plan: c.name ?? c.id, account: c.account === "default" ? tSubs("account.default") : (c.account ?? "") });
  return knownId(c.id) ? tStatus(`name.${c.id}`) : (c.name ?? c.id.replace(/^provider:/, ""));
}

/** HH:MM in the viewer's time zone. */
const hhmm = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";

const hasReason = (code: string): code is keyof typeof statusStrings.reason => code in statusStrings.reason;

function sentence(c: SystemComponent): string {
  // M6.5: a subscription account's tightest usage window, and the Metrics rollup worker (M6 carry-over).
  if (c.id.startsWith("subscription:")) return `${windowText(c.window)} · ${sourceText(c.window)}`;
  if (c.id === "rollups") {
    const n = c.pending_buckets ?? 0;
    return c.state === "stopped" ? tSubs("status.rollupsStopped", { n }) : c.state === "behind" ? tSubs("status.rollupsBehind", { n }) : tSubs("status.rollupsOk");
  }
  const key = knownId(c.id) ? c.id : "provider";
  if (key === "local_profile") {
    const vram = c.vram_gb != null ? `${c.vram_gb} GB` : tStatus("unknownGpu");
    return c.status === "ok"
      ? tStatus("ok.local_profile", { vram, label: c.label ?? c.profile ?? "" })
      : tStatus("degraded.local_profile", { label: c.label ?? c.profile ?? "", models: (c.missing ?? []).join(", ") });
  }
  if (key === "agent_sandbox" && c.status !== "ok") return tStatus("degraded.agent_sandbox", { reason: c.reason ?? "" });
  if (c.status === "ok") return tStatus(`ok.${key}` as StatusKey);
  if (c.status === "degraded" && key === "model_sync") return tStatus("degraded.model_sync");
  if (c.code === "quota_high" && c.quota) {
    const pct = Math.round(c.quota.fraction * 100);
    return tStatus(c.quota.window === "day" ? "reason.quota_day" : "reason.quota_minute", { pct, time: hhmm(c.until) });
  }
  if (c.code && !c.until && c.code in statusStrings.now) return tStatus(`now.${c.code as keyof typeof statusStrings.now}`);
  if (c.code && hasReason(c.code)) return tStatus(`reason.${c.code}`, { time: hhmm(c.until) });
  if (key === "classifier") return tStatus("degraded.classifier");
  return tStatus(`down.${key}` as StatusKey);
}

function fixOf(c: SystemComponent): { kind: InAppFix; arg?: string } | { instruction: string } | null {
  if (!c.fix) return null;
  if (c.fix === "resync" || c.fix === "recheck_cli" || c.fix === "pull_models" || c.fix === "rebuild_rollups") return { kind: c.fix };
  if (c.fix.startsWith("retest:")) return { kind: "retest", arg: c.fix.slice(7) };
  return c.fix in statusStrings.instruction ? { instruction: tStatus(`instruction.${c.fix}` as StatusKey) } : null;
}

/** Every component Switchboard runs on, with an in-app fix where there is one (M1.5, self-healing). */
/** M4b (ADR 0007): Paperclip runs without a login, so Status always says so, with the loopback check that
 * makes that acceptable (icon + text, never colour alone; Simple mode too). */
function PaperclipNotesView({ notes }: { notes: PaperclipNotes }) {
  const lb = notes.loopback;
  return (
    <ul className="grid gap-1 text-ink-muted">
      {notes.auth === "local_trusted" && (
        <li className="flex items-start gap-1.5">
          <LockOpen aria-hidden className="mt-0.5 size-4 shrink-0 text-warn" />
          <span>{tStatus("paperclip.noLogin")}</span>
        </li>
      )}
      {lb && (
        <li className="flex items-start gap-1.5">
          {!lb.checked ? (
            <HelpCircle aria-hidden className="mt-0.5 size-4 shrink-0" />
          ) : lb.ok ? (
            <ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-ok" />
          ) : (
            <ShieldAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-err" />
          )}
          <span>
            {!lb.checked
              ? tStatus("paperclip.loopbackUnknown")
              : lb.ok
                ? tStatus("paperclip.loopbackOk", { addresses: lb.addresses.join(", ") })
                : tStatus("paperclip.loopbackBad", { addresses: lb.addresses.join(", ") })}
          </span>
        </li>
      )}
    </ul>
  );
}

export function StatusScreen({ data }: { data: ComponentsResponse }) {
  const router = useRouter();
  const { push } = useToast();
  const { mode } = usePrefs();
  const [busy, setBusy] = React.useState<string | null>(null);
  const [failed, setFailed] = React.useState<Record<string, { code?: string; detail?: string | null }>>({});
  const [refreshing, startRefresh] = React.useTransition();
  const down = data.components.filter((c) => c.status !== "ok").length;

  const run = async (c: SystemComponent, kind: InAppFix, arg?: string) => {
    setBusy(c.id);
    let r: ActionResult<unknown>;
    if (kind === "resync") r = await resyncModels();
    else if (kind === "recheck_cli") r = await cliCheck();
    else if (kind === "pull_models") r = await pullModels();
    else if (kind === "rebuild_rollups") r = await runRollups();
    else {
      const t = await testConnection(arg ?? "");
      r = t.ok && !t.data.ok ? { ok: false, error: t.data.error ?? "", code: t.data.error_code, detail: t.data.error } : t;
    }
    setBusy(null);
    if (r.ok) {
      setFailed((f) => Object.fromEntries(Object.entries(f).filter(([k]) => k !== c.id)));
      push({ tone: "success", title: tStatus(`done.${kind}`) });
    } else setFailed((f) => ({ ...f, [c.id]: { code: r.ok ? undefined : r.code, detail: r.ok ? null : (r.detail ?? r.error) } }));
    router.refresh();
  };

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status" className="text-lg font-semibold">
          {down === 0 ? tStatus("allOk") : tStatus("someDown", { count: down })}
        </p>
        <Button size="sm" variant="glass" loading={refreshing} onClick={() => startRefresh(() => router.refresh())}>
          <RefreshCw aria-hidden className="size-4" />
          {tStatus("refresh")}
        </Button>
      </div>
      <GlassPanel as="section" tone="strong" aria-label={tStatus("title")} className="p-0">
        <ul className="divide-y divide-hairline">
          {data.components.map((c) => {
            const fix = c.status === "ok" ? null : fixOf(c);
            const err = failed[c.id];
            return (
              <li key={c.id} className="grid gap-2 p-4 sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)_auto] sm:items-start sm:gap-4">
                <div className="grid gap-1">
                  <p className="truncate font-semibold">{label(c)}</p>
                  <StatusBadge
                    status={c.status === "ok" ? "healthy" : c.status === "degraded" ? "warning" : "error"}
                  />
                </div>
                <div className="grid min-w-0 gap-1.5 text-sm">
                  {/* Times are formatted in the viewer's zone; the server may render another. */}
                  <p className={c.status === "ok" ? "text-ink-muted" : "text-ink"} suppressHydrationWarning>
                    {sentence(c)}
                  </p>
                  {c.id === "paperclip" && c.notes && <PaperclipNotesView notes={c.notes} />}
                  {fix && "instruction" in fix && (
                    <p className="flex items-start gap-1.5 text-ink-muted">
                      <Wrench aria-hidden className="mt-0.5 size-4 shrink-0" />
                      <span>
                        <span className="font-semibold text-ink">{tStatus("howTo")}: </span>
                        {fix.instruction}
                      </span>
                    </p>
                  )}
                  {err && <ErrorNote live code={err.code} detail={err.detail} />}
                  {mode === "pro" && c.detail && !err && (
                    <details className="text-xs text-ink-muted">
                      <summary className="cursor-pointer font-semibold select-none">{tErr("details")}</summary>
                      <pre className="solid-panel mt-1 max-h-32 overflow-auto p-2 font-mono break-words whitespace-pre-wrap">{c.detail}</pre>
                    </details>
                  )}
                </div>
                {fix && "kind" in fix && (
                  <Button size="sm" variant="glass" loading={busy === c.id} onClick={() => run(c, fix.kind, fix.arg)}>
                    {tStatus(`fix.${fix.kind}`)}
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      </GlassPanel>
    </div>
  );
}
