"use client";

import * as React from "react";
import { FlaskConical } from "lucide-react";
import { useToast } from "@/components/kit/Toast";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { setProjectTests } from "@/app/jobs/actions";
import type { ProjectTests } from "@/lib/router-types";
import { tTests } from "@/i18n/tests";

/**
 * Settings → Projects (M4.5b, ADR 0024): the command Switchboard runs itself after a job's last step. A
 * suggestion read from the project's files is offered, never saved until you confirm; network is off unless
 * you turn it on.
 */
export function ProjectTestsBlock({ projectId, initial }: { projectId: number; initial: ProjectTests }) {
  const { push } = useToast();
  const ids = React.useId();
  const [saved, setSaved] = React.useState<ProjectTests>(initial);
  const [value, setValue] = React.useState(initial.command ?? "");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const suggestion = initial.suggestion;

  const save = async (change: { command?: string | null; network?: boolean }) => {
    setBusy(true);
    setError(null);
    const r = await setProjectTests(projectId, change);
    setBusy(false);
    if (!r.ok) return setError(r.error);
    setSaved((cur) => ({ ...cur, ...r.data }));
    setValue(r.data.command ?? "");
    if (change.command !== undefined) push({ tone: "success", title: r.data.command ? tTests("settings.saved") : tTests("settings.cleared") });
  };
  const dirty = value.trim() !== (saved.command ?? "");

  return (
    <section aria-labelledby={`${ids}-h`} className="grid gap-2 border-t border-hairline pt-3 text-sm">
      <h3 id={`${ids}-h`} className="flex items-center gap-1.5 font-semibold">
        <FlaskConical aria-hidden className="size-4 text-ink-muted" /> {tTests("settings.title")}
      </h3>
      <p className="text-[0.8125rem] text-ink-muted">{tTests("settings.lead")}</p>
      <form
        className="grid gap-1.5"
        onSubmit={(e) => {
          e.preventDefault();
          void save({ command: value.trim() || null });
        }}
      >
        <label htmlFor={`${ids}-cmd`} className="font-semibold">
          {tTests("settings.command")}
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <input
            id={`${ids}-cmd`}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            maxLength={400}
            spellCheck={false}
            autoComplete="off"
            placeholder={tTests("settings.placeholder")}
            aria-describedby={`${ids}-help`}
            className="min-h-(--ctl) min-w-0 flex-1 rounded-control border border-hairline bg-glass-strong px-3 font-mono text-[0.8125rem]"
          />
          <Button type="submit" size="sm" loading={busy} disabled={!dirty}>
            {tTests("settings.save")}
          </Button>
          {saved.command && (
            <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => save({ command: null })}>
              {tTests("settings.clear")}
            </Button>
          )}
        </div>
        <p id={`${ids}-help`} className="text-[0.8125rem] text-ink-muted">
          {saved.command ? tTests("settings.help") : tTests("settings.none")}
        </p>
      </form>
      {suggestion && suggestion.command !== saved.command && (
        <p className="flex flex-wrap items-center gap-2">
          <span>{tTests("settings.suggested", { command: suggestion.command, why: suggestion.why })}</span>
          <Button type="button" size="sm" variant="glass" disabled={busy} onClick={() => save({ command: suggestion.command })}>
            {tTests("settings.useThis")}
          </Button>
        </p>
      )}
      {!suggestion && !saved.command && <p className="text-[0.8125rem] text-ink-muted">{initial.checked === false ? tTests("settings.unchecked") : tTests("settings.noSuggestion")}</p>}
      <label className="flex items-center gap-2 font-semibold">
        <Switch checked={saved.network} disabled={busy} onCheckedChange={(v) => save({ network: v })} aria-describedby={`${ids}-net`} />
        {tTests("settings.network")}
      </label>
      <p id={`${ids}-net`} className="text-[0.8125rem] text-ink-muted">
        {saved.network ? tTests("settings.networkOn") : tTests("settings.networkOff")}
      </p>
      {error && (
        <p role="alert" className="text-err">
          {error}
        </p>
      )}
    </section>
  );
}
