"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { ImageIcon, Lock, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GlassPanel } from "@/components/kit/GlassPanel";
import { Segmented } from "@/components/kit/Segmented";
import { EmptyState } from "@/components/kit/EmptyState";
import { useToast } from "@/components/kit/Toast";
import { generateImage, loadMore, planImage } from "@/app/studio/actions";
import type { GenerateInput, MediaItem, MediaModelOption, MediaOptions, MediaPage, MediaPlan } from "@/lib/media-types";
import { cn } from "@/lib/cn";
import { tStudio } from "@/i18n/studio";

// Radix Dialog loads only when an image is opened (it is not needed to see or make images).
const ItemDialog = dynamic(() => import("./ItemDialog"), { ssr: false });

const COUNTS = ["1", "2", "3", "4"] as const;
const usd = (v: number) => (v > 0 && v < 0.01 ? "<$0.01" : `$${v.toFixed(2)}`);
const int = (v: number) => Math.round(v).toLocaleString("en-US");

export function StudioScreen({ options, initial }: { options: MediaOptions; initial: MediaPage }) {
  const { push } = useToast();
  const ids = React.useId();
  const [prompt, setPrompt] = React.useState("");
  const [aspect, setAspect] = React.useState(options.aspects[0] ?? "1:1");
  const [count, setCount] = React.useState<(typeof COUNTS)[number]>("1");
  const [model, setModel] = React.useState("auto");
  const [priv, setPriv] = React.useState(false);
  // The plan is kept with the exact input it answers, so a changed form never shows a stale cost.
  const [planned, setPlanned] = React.useState<{ key: string; plan: MediaPlan | null } | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [items, setItems] = React.useState<MediaItem[]>(initial.items);
  const [next, setNext] = React.useState(initial.next);
  const [more, setMore] = React.useState(false);
  const [open, setOpen] = React.useState<MediaItem | null>(null);
  const [whyOpen, setWhyOpen] = React.useState(false); // survives re-planning as the form changes
  const promptRef = React.useRef<HTMLTextAreaElement>(null);

  const models = options.groups.flatMap((g) => g.models);
  const input: GenerateInput = { prompt: prompt.trim(), aspect, count: Number(count), model, private: priv };
  const key = JSON.stringify(input);
  const plan = planned?.key === key ? planned.plan : null;
  const planning = !!input.prompt && planned?.key !== key;

  // Ask the router who would make it (and the cost / free amount) a moment after the form stops changing.
  React.useEffect(() => {
    if (!input.prompt) return;
    let live = true;
    const h = window.setTimeout(async () => {
      const r = await planImage(JSON.parse(key) as GenerateInput);
      if (!live) return;
      setPlanned({ key, plan: r.ok ? r.data : null });
      if (!r.ok) setError(r.error);
    }, 400);
    return () => {
      live = false;
      window.clearTimeout(h);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` is the whole input
  }, [key]);

  const chosen = plan?.decision.candidates[0] ?? null;
  const generate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.prompt) {
      setError(tStudio("form.prompt"));
      promptRef.current?.focus();
      return;
    }
    setBusy(true);
    setError(null);
    const r = await generateImage(input);
    setBusy(false);
    if (!r.ok) {
      setError(r.code === "policy_refused" ? `${r.error}` : r.error);
      return;
    }
    setItems((xs) => [...r.data.items, ...xs]);
    const label = r.data.decision.chip?.label ?? r.data.items[0]?.model ?? "";
    push({ tone: "success", title: tStudio("done.title", { n: r.data.items.length }), body: tStudio("done.body", { model: label }) });
    const again = await planImage(input);
    if (again.ok) setPlanned({ key, plan: again.data });
  };

  const loadNext = async () => {
    if (!next) return;
    setMore(true);
    const r = await loadMore(next);
    setMore(false);
    if (!r.ok) return push({ tone: "error", title: r.error });
    setItems((xs) => [...xs, ...r.data.items.filter((n) => !xs.some((x) => x.id === n.id))]);
    setNext(r.data.next);
  };

  const onDeleted = (id: number) => {
    setItems((xs) => xs.filter((x) => x.id !== id));
    setOpen(null);
    push({ tone: "success", title: tStudio("item.deleted") });
  };
  const onReuse = (it: MediaItem) => {
    setPrompt(it.prompt);
    if (it.private) setPriv(true);
    setOpen(null);
    window.setTimeout(() => promptRef.current?.focus(), 0);
  };

  return (
    <div className="grid gap-6">
      <GlassPanel as="section" tone="strong" aria-labelledby={`${ids}-h`} className="grid gap-5">
        <h2 id={`${ids}-h`} className="sr-only">
          {tStudio("form.label")}
        </h2>
        <form onSubmit={generate} noValidate className="grid gap-5">
          <div className="grid gap-1.5">
            <label htmlFor={`${ids}-p`} className="text-sm font-semibold">
              {tStudio("form.prompt")}
            </label>
            <textarea
              id={`${ids}-p`}
              ref={promptRef}
              value={prompt}
              maxLength={2000}
              rows={3}
              onChange={(e) => {
                setPrompt(e.target.value);
                setError(null);
              }}
              placeholder={tStudio("form.placeholder")}
              aria-describedby={`${ids}-ph`}
              className="min-h-24 resize-y rounded-control border border-hairline bg-glass-strong px-3 py-2"
            />
            <p id={`${ids}-ph`} className="text-[0.8125rem] text-ink-muted">
              {tStudio("form.promptHelp")}
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
            <div className="grid gap-1.5">
              <span className="text-sm font-semibold" aria-hidden>
                {tStudio("form.aspect")}
              </span>
              <Segmented label={tStudio("form.aspect")} value={aspect} options={options.aspects.map((a) => ({ value: a, label: a }))} onChange={setAspect} />
            </div>
            <div className="grid gap-1.5">
              <span className="text-sm font-semibold" aria-hidden>
                {tStudio("form.count")}
              </span>
              <Segmented label={tStudio("form.count")} value={count} options={COUNTS.map((c) => ({ value: c, label: c }))} onChange={setCount} />
            </div>
            <label className="flex min-h-8 items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={priv} onChange={(e) => setPriv(e.target.checked)} className="size-4 accent-[var(--accent-strong)]" />
              <Lock aria-hidden className="size-4 text-ink-muted" />
              {tStudio("form.private")}
            </label>
          </div>
          <ModelPicker groups={options.groups} value={model} onChange={setModel} name={`${ids}-m`} />
          <PlanLine plan={plan} planning={planning} hasPrompt={!!input.prompt} models={models} count={Number(count)} whyOpen={whyOpen} onWhy={setWhyOpen} />
          {error && (
            <p role="alert" className="text-sm text-err">
              {error}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" loading={busy} disabled={busy || (!!input.prompt && !planning && !chosen)}>
              <Sparkles aria-hidden className="size-4" /> {tStudio("form.generate")}
            </Button>
            {busy && (
              <span role="status" className="text-sm text-ink-muted">
                {tStudio(chosen?.group === "local" ? "form.generatingLocal" : "form.generating", { n: Number(count) })}
              </span>
            )}
          </div>
        </form>
      </GlassPanel>

      <section aria-labelledby={`${ids}-g`} className="grid gap-4">
        <h2 id={`${ids}-g`} className="font-display text-xl font-bold tracking-tight">
          {tStudio("gallery.title")}
        </h2>
        {items.length === 0 ? (
          <GlassPanel tone="strong">
            <EmptyState headingAs="h3" title={tStudio("gallery.title")} body={tStudio("gallery.empty")} icon={<ImageIcon aria-hidden className="size-6" />} />
          </GlassPanel>
        ) : (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {items.map((it) => (
              <li key={it.id}>
                <button
                  type="button"
                  onClick={() => setOpen(it)}
                  aria-label={tStudio("gallery.open", { prompt: it.private ? tStudio("gallery.private") : it.prompt })}
                  className="group relative block aspect-square w-full overflow-hidden rounded-panel border border-hairline bg-glass-strong"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element -- same-origin proxy, sized box, no optimiser */}
                  <img
                    src={`/api/media/${it.id}/thumb`}
                    alt=""
                    width={256}
                    height={256}
                    loading="lazy"
                    decoding="async"
                    className="size-full object-cover transition-transform duration-(--d-base) group-hover:scale-[1.03]"
                  />
                  {it.private && (
                    <span className="absolute top-2 left-2 inline-flex items-center gap-1 rounded-chip bg-glass-strong px-2 py-0.5 text-xs font-semibold">
                      <Lock aria-hidden className="size-3" /> {tStudio("gallery.private")}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
        {next && (
          <div>
            <Button type="button" variant="glass" size="sm" loading={more} onClick={loadNext}>
              {tStudio("gallery.more")}
            </Button>
          </div>
        )}
      </section>
      {open && <ItemDialog item={open} models={models} onClose={() => setOpen(null)} onDeleted={onDeleted} onReuse={onReuse} />}
    </div>
  );
}

function ModelPicker({ groups, value, onChange, name }: { groups: MediaOptions["groups"]; value: string; onChange: (v: string) => void; name: string }) {
  const row = (id: string, title: string, chips: React.ReactNode, disabled: boolean, note?: string | null) => (
    <label
      key={id}
      className={cn(
        "flex items-start gap-2.5 rounded-control border p-3 text-sm",
        value === id ? "border-accent bg-accent-soft" : "border-hairline",
        disabled ? "opacity-70" : "cursor-pointer hover:bg-pill-active",
      )}
    >
      <input type="radio" name={name} value={id} checked={value === id} disabled={disabled} onChange={() => onChange(id)} className="mt-0.5 size-4 accent-[var(--accent-strong)]" />
      <span className="grid gap-1">
        <span className="font-semibold">{title}</span>
        {chips}
        {note && <span className="text-[0.8125rem] text-ink-muted">{note}</span>}
      </span>
    </label>
  );
  const chip = (text: string) => <span className="inline-flex w-fit rounded-chip border border-hairline bg-glass-strong px-2 py-0.5 text-xs font-medium">{text}</span>;
  const chipsFor = (m: MediaModelOption) => (
    <span className="flex flex-wrap gap-1.5">
      {chip(tStudio("licence", { licence: m.licence }))}
      {m.price_usd != null && chip(`${usd(m.price_usd)} / image`)}
    </span>
  );
  return (
    <fieldset className="grid gap-3">
      <legend className="mb-1 text-sm font-semibold">{tStudio("form.model")}</legend>
      {row("auto", tStudio("form.auto"), null, false)}
      {groups.map((g) =>
        g.models.length ? (
          <div key={g.id} className="grid gap-2">
            <p className="text-xs font-bold tracking-wide text-ink-muted uppercase">{tStudio(`group.${g.id}`)}</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {g.models.map((m) => row(m.id, m.name, chipsFor(m), !m.available, m.available ? m.terms : tStudio("unavailable", { reason: m.reason ?? "" })))}
            </div>
          </div>
        ) : null,
      )}
    </fieldset>
  );
}

function PlanLine({
  plan,
  planning,
  hasPrompt,
  models,
  count,
  whyOpen,
  onWhy,
}: {
  plan: MediaPlan | null;
  planning: boolean;
  hasPrompt: boolean;
  models: MediaModelOption[];
  count: number;
  whyOpen: boolean;
  onWhy: (open: boolean) => void;
}) {
  if (!hasPrompt) return null;
  if (planning && !plan) return <p className="text-sm text-ink-muted">{tStudio("plan.checking")}</p>;
  if (!plan) return null;
  const c = plan.decision.candidates[0];
  const name = c ? (models.find((m) => m.id === c.model)?.name ?? c.label) : "";
  let line: string;
  if (!c) line = plan.decision.error ?? tStudio("plan.none");
  else if (c.group === "free") line = tStudio("plan.free", { model: name, neurons: int(plan.neurons ?? c.neurons), left: int(plan.free_left ?? 0) });
  else if (c.group === "local") line = tStudio("plan.local", { model: name });
  else line = tStudio("plan.paid", { model: name, cost: (plan.cost_usd ?? 0).toFixed(2), n: count, spent: plan.spent_today_usd.toFixed(2), cap: plan.daily_cap_usd.toFixed(2) });
  return (
    <div className="grid gap-1.5 rounded-control border border-hairline bg-glass p-3 text-sm" aria-live="polite">
      <p className={cn("font-semibold tabular-nums", !c && "text-err")}>{line}</p>
      {c?.group === "free" && (
        <p className="text-[0.8125rem] text-ink-muted">
          {tStudio("plan.resets")} {tStudio("plan.billed")}
        </p>
      )}
      {plan.decision.why.length > 0 && (
        <details className="text-[0.8125rem]" open={whyOpen} onToggle={(e) => onWhy(e.currentTarget.open)}>
          <summary className="cursor-pointer font-semibold text-accent-strong">{tStudio("why")}</summary>
          <ul className="mt-1.5 grid list-disc gap-1 pl-5 text-ink-muted">
            {plan.decision.why.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
