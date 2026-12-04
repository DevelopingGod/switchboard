"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/kit/Toast";
import { saveStudioSettings } from "@/app/studio/actions";
import type { StudioSettings } from "@/lib/media-types";
import { tStudio, type StudioKey } from "@/i18n/studio";
import { Field, Section } from "./Section";

const input = "min-h-(--ctl) rounded-control border border-hairline bg-glass-strong px-3 tabular-nums";

/** Settings → Studio (M5a): paid image models off by default, per-image and daily caps, the local size. */
export default function StudioSection({ data }: { data: StudioSettings }) {
  const router = useRouter();
  const { push } = useToast();
  const ids = React.useId();
  const [paid, setPaid] = React.useState(data.paid_enabled);
  const [max, setMax] = React.useState(String(data.max_image_usd));
  const [cap, setCap] = React.useState(String(data.daily_cap_usd));
  const [size, setSize] = React.useState(data.local_size);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const m = Number(max.replace(/^\$/, ""));
    const c = Number(cap.replace(/^\$/, ""));
    if (!(Number.isFinite(m) && m >= 0 && m <= 5 && Number.isFinite(c) && c >= 0 && c <= 100)) return setError(tStudio("settings.bad"));
    setBusy(true);
    setError(null);
    const r = await saveStudioSettings({ paid_enabled: paid, max_image_usd: m, daily_cap_usd: c, local_size: size });
    setBusy(false);
    if (!r.ok) return setError(r.error);
    push({ tone: "success", title: tStudio("settings.saved") });
    router.refresh();
  };

  return (
    <Section id="studio" title={tStudio("settings.title")}>
      <p className="text-sm text-ink-muted">{tStudio("settings.intro")}</p>
      <form onSubmit={submit} noValidate className="grid gap-4">
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input type="checkbox" checked={paid} onChange={(e) => setPaid(e.target.checked)} className="size-4 accent-[var(--accent-strong)]" />
          {tStudio("settings.paid")}
        </label>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={tStudio("settings.maxImage")} htmlFor={`${ids}-m`}>
            <input id={`${ids}-m`} className={input} inputMode="decimal" value={max} onChange={(e) => setMax(e.target.value)} />
          </Field>
          <Field label={tStudio("settings.dailyCap")} htmlFor={`${ids}-c`}>
            <input id={`${ids}-c`} className={input} inputMode="decimal" value={cap} onChange={(e) => setCap(e.target.value)} />
          </Field>
          <Field label={tStudio("settings.localSize")} htmlFor={`${ids}-s`}>
            <select id={`${ids}-s`} className={input} value={size} onChange={(e) => setSize(e.target.value)}>
              {data.local_sizes.map((s) => (
                <option key={s} value={s}>
                  {s === "local-512" || s === "local-768" ? tStudio(`settings.size.${s}` as StudioKey) : s}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <p className="text-sm tabular-nums">{tStudio("settings.spent", { spent: `$${data.spent_today_usd.toFixed(2)}` })}</p>
        {error && (
          <p role="alert" className="text-sm text-err">
            {error}
          </p>
        )}
        <div>
          <Button type="submit" size="sm" loading={busy}>
            {tStudio("settings.save")}
          </Button>
        </div>
      </form>
    </Section>
  );
}
