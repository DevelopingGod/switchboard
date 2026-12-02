import { Bot, Network, Package, Workflow } from "lucide-react";
import { GlassPanel } from "@/components/kit/GlassPanel";
import type { FlowStep, JobPacks, JobPhase } from "@/lib/packs-types";
import { tPacks } from "@/i18n/packs";

/** The job page's Packs panel (M4.5a): its workflow step, what each pack set up (git-ignored), and the graph.
 * M4.5b: each step's agent, with "Why this?" (the role list in its order, and what happened down it). */
export function JobPacksPanel({ packs, step, phases }: { packs: JobPacks | null; step: FlowStep | null; phases?: JobPhase[] | null }) {
  const g = packs?.graphify;
  const entries = Object.entries(packs?.packs ?? {});
  return (
    <GlassPanel as="section" tone="strong" aria-labelledby="job-packs-h" className="grid gap-2.5 text-sm">
      <h2 id="job-packs-h" className="label">
        {tPacks("job.panel")}
      </h2>
      {step && (
        <p className="flex items-start gap-1.5">
          <Workflow aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" />
          <span>
            <span className="font-semibold">{step.label}</span>
            <br />
            {tPacks("job.step", { n: step.index + 1, count: step.count, step: step.step })}
          </span>
        </p>
      )}
      {phases && phases.length > 0 && (
        <div className="grid gap-1">
          <h3 className="text-[0.8125rem] font-semibold text-ink-muted">{tPacks("job.phases")}</h3>
          <ul className="grid gap-1.5" data-testid="job-phases">
            {phases.map((p) => (
              <li key={p.step} className="grid gap-0.5">
                <span className="flex items-start gap-1.5">
                  <Bot aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" />
                  <span className={p.agent ? "font-semibold" : "text-ink-muted"}>
                    {p.agent ? tPacks("job.phaseAgent", { step: p.label, agent: p.agent_label ?? p.agent }) : tPacks("job.phasePending", { step: p.label })}
                  </span>
                </span>
                {p.why && (
                  <details className="pl-5.5">
                    <summary className="w-fit cursor-pointer text-[0.8125rem] font-semibold text-accent-strong underline underline-offset-2">{tPacks("job.why")}</summary>
                    <p className="mt-1 text-[0.8125rem] text-ink-muted">{p.why}</p>
                  </details>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
      {packs?.state === "setting_up" && <p className="text-ink-muted">{tPacks("job.settingUp")}</p>}
      {entries.map(([id, p]) => (
        <div key={id} className="grid gap-0.5">
          <p className="flex items-center gap-1.5 font-semibold">
            <Package aria-hidden className="size-4 shrink-0 text-ink-muted" />
            {tPacks("job.setUp", { name: p.name, version: p.version })}
          </p>
          <p className="text-ink-muted">{tPacks("job.owned", { n: p.owned.length })}</p>
          {p.edits.length > 0 && <p className="text-ink-muted">{tPacks("job.edits", { n: p.edits.length })}</p>}
        </div>
      ))}
      {(packs?.refused ?? []).map((r) => (
        <p key={r.id} className="text-ink-muted">
          {tPacks("job.refused", { reason: r.reason })}
        </p>
      ))}
      {g && (g.used || g.control || g.reason) && (
        <p className="flex items-start gap-1.5">
          <Network aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" />
          <span>
            {g.used
              ? tPacks("job.graphUsed", { nodes: g.nodes ?? "?" })
              : g.control
                ? tPacks("job.graphControl")
                : tPacks("job.graphNot", { reason: g.reason ?? "" })}
          </span>
        </p>
      )}
    </GlassPanel>
  );
}
