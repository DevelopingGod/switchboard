"use client";

import * as React from "react";
import { Archive, CheckSquare, FileText, Square } from "lucide-react";
import { Markdown } from "@/components/chat/Markdown";
import { loadProposalCard } from "@/app/jobs/actions";
import type { ProposalCardData } from "@/lib/packs-types";
import { tPacks } from "@/i18n/packs";

/**
 * M4.5b: a workflow job's proposal as a card — why and what (proposal.md), the design, tasks.md as a
 * read-only checklist with its count, and the specs folded. Read live from the job's copy, so it follows
 * apply ticking tasks and archive moving the folder. Its own chunk: only the step gate and the Proposal tab
 * load it.
 */
export default function ProposalCard({ jobId, stamp }: { jobId: number; stamp: string }) {
  const [card, setCard] = React.useState<ProposalCardData | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const ids = React.useId();
  React.useEffect(() => {
    let alive = true;
    void loadProposalCard(jobId).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setCard(r.data);
        setError(null);
      } else setError(r.error);
    });
    return () => {
      alive = false;
    };
  }, [jobId, stamp]);

  if (error) return <p className="text-sm text-ink-muted">{error.includes("No proposal") ? tPacks("job.proposalNone") : error}</p>;
  if (!card) return <p className="min-h-24 text-sm text-ink-muted">{tPacks("job.proposalLoading")}</p>;
  const by = (k: string) => card.files.filter((f) => f.kind === k);
  const sections: { kind: string; title: string }[] = [
    { kind: "proposal", title: tPacks("job.proposalWhy") },
    { kind: "design", title: tPacks("job.proposalDesign") },
  ];
  const specs = by("spec");
  return (
    <article aria-labelledby={`${ids}-h`} data-testid="proposal-card" className="grid min-w-0 gap-4 text-sm">
      <header className="grid gap-0.5">
        <h3 id={`${ids}-h`} className="flex flex-wrap items-center gap-2 font-display text-lg font-bold tracking-tight break-all">
          <FileText aria-hidden className="size-5 shrink-0 text-accent-strong" /> {card.change}
          {card.archived && (
            <span className="inline-flex items-center gap-1 rounded-chip bg-glass-strong px-2 text-[0.75rem] font-semibold text-ink-muted">
              <Archive aria-hidden className="size-3.5" /> {tPacks("job.proposalArchived")}
            </span>
          )}
        </h3>
        <p className="font-mono text-[0.75rem] break-all text-ink-muted">{tPacks("job.proposalFrom", { dir: card.dir })}</p>
      </header>
      {sections.map(({ kind, title }) =>
        by(kind).map((f) => (
          <section key={f.path} aria-label={title} className="grid min-w-0 gap-1 leading-relaxed break-words">
            <h4 className="label">{title}</h4>
            <Markdown text={f.text} />
            {f.truncated && <p className="text-[0.8125rem] text-ink-muted">{tPacks("job.proposalTruncated")}</p>}
          </section>
        )),
      )}
      {card.total > 0 && (
        <section aria-labelledby={`${ids}-tasks`} className="grid gap-1.5">
          <h4 id={`${ids}-tasks`} className="label flex flex-wrap items-baseline gap-2">
            {tPacks("job.proposalTasks")}
            <span className="font-normal tabular-nums normal-case">{tPacks("job.proposalTasksDone", { done: card.done, total: card.total })}</span>
          </h4>
          <progress value={card.done} max={card.total} aria-label={tPacks("job.proposalTasksDone", { done: card.done, total: card.total })} className="h-1.5 w-full max-w-xs accent-accent-strong" />
          <ul className="grid gap-1">
            {card.tasks.map((task, i) => (
              <li key={i} className="flex items-start gap-1.5">
                {task.done ? <CheckSquare aria-hidden className="mt-0.5 size-4 shrink-0 text-ok" /> : <Square aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" />}
                <span className={task.done ? "text-ink-muted" : undefined}>
                  <span className="sr-only">{task.done ? tPacks("job.proposalTaskDone") : tPacks("job.proposalTaskTodo")} </span>
                  {task.text}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {specs.length > 0 && (
        <section aria-labelledby={`${ids}-specs`} className="grid gap-1.5">
          <h4 id={`${ids}-specs`} className="label">
            {tPacks("job.proposalSpecs")}
          </h4>
          {specs.map((f) => (
            <details key={f.path} className="min-w-0 rounded-control border border-hairline p-2">
              <summary className="cursor-pointer font-mono text-[0.8125rem] break-all">{f.name}</summary>
              <div className="mt-2 min-w-0 leading-relaxed break-words">
                <Markdown text={f.text} />
              </div>
            </details>
          ))}
        </section>
      )}
    </article>
  );
}
