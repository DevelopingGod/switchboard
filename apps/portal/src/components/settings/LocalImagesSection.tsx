"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Download, ShieldCheck, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/kit/Toast";
import { cancelLocalImagesJob, installLocalImages, localImages, localImagesJob, removeLocalImages } from "@/app/studio/actions";
import { bytes } from "@/lib/job-format";
import type { LocalImageJob, LocalImageStatus } from "@/lib/media-types";
import { tStudio } from "@/i18n/studio";
import { Section } from "./Section";

const box = "rounded-control border border-hairline bg-glass p-3 text-sm";

/**
 * Settings → Local images (M5a, ADR 0025): optional and off until installed. Shows the download and disk size,
 * every file's licence and the free space before anything is fetched; the install runs in hostprobe as a job.
 */
export default function LocalImagesSection({ view }: { view: LocalImageStatus }) {
  const router = useRouter();
  const { push } = useToast();
  const [job, setJob] = React.useState<LocalImageJob | null>(null);
  const [busy, setBusy] = React.useState<null | "install" | "remove" | "verify">(null);
  const [confirm, setConfirm] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const running = job?.state === "running";
  const known = view.download_bytes != null; // false when hostprobe couldn't be asked
  const need = (view.download_bytes ?? 0) + 1024 ** 3;
  const short = known && view.free_bytes != null && !view.installed && view.free_bytes < need;

  // Poll the install job until it ends (hostprobe keeps it; this page may be reloaded meanwhile).
  React.useEffect(() => {
    if (!job || job.state !== "running") return;
    const h = window.setTimeout(async () => {
      const r = await localImagesJob(job.id);
      if (!r.ok) return setError(r.error);
      setJob(r.data);
      if (r.data.state === "ok") {
        push({ tone: "success", title: tStudio("local.done") });
        router.refresh();
      } else if (r.data.state !== "running") {
        setError(tStudio("local.failed", { reason: r.data.tail?.at(-1) ?? r.data.state }));
      }
    }, 1500);
    return () => window.clearTimeout(h);
  }, [job, push, router]);

  const install = async () => {
    setBusy("install");
    setError(null);
    const r = await installLocalImages();
    setBusy(null);
    if (!r.ok) return setError(r.error);
    setJob(r.data);
  };
  const cancel = async () => {
    if (job) await cancelLocalImagesJob(job.id);
  };
  const remove = async () => {
    setBusy("remove");
    const r = await removeLocalImages();
    setBusy(null);
    setConfirm(false);
    if (!r.ok) return setError(r.error);
    push({ tone: "success", title: tStudio("local.removed") });
    router.refresh();
  };
  const verify = async () => {
    setBusy("verify");
    setError(null);
    const r = await localImages(true);
    setBusy(null);
    if (!r.ok) return setError(r.error);
    if (r.data.problem) setError(r.data.problem);
    else push({ tone: "success", title: tStudio("local.verified") });
    router.refresh();
  };

  const done = job?.result?.done ?? 0;
  const total = job?.result?.total ?? view.download_bytes ?? 0;
  const progress = tStudio("local.installing", { done: bytes(done), total: bytes(total) });
  return (
    <Section id="images" title={tStudio("local.title")}>
      <p className="text-sm text-ink-muted">{tStudio("local.intro")}</p>
      {view.name && <p className="text-sm font-semibold">{tStudio("local.model", { name: view.name, version: view.version ?? "" })}</p>}
      {!known ? (
        <p className={box}>{tStudio("local.down", { reason: view.reason ?? "" })}</p>
      ) : view.supported === false ? (
        <p className={box}>{tStudio("local.notSupported", { reason: view.reason ?? "" })}</p>
      ) : (
        <>
          <p className="text-sm tabular-nums">
            {tStudio("local.download", { size: bytes(view.download_bytes), disk: bytes(view.disk_bytes) })}
            {view.free_bytes != null && ` ${tStudio("local.free", { free: bytes(view.free_bytes) })}`}
          </p>
          {short && <p className="text-sm text-warn">{tStudio("local.short", { need: bytes(need) })}</p>}
          {view.installed && view.location && <p className="text-[0.8125rem] break-all text-ink-muted">{tStudio("local.installed", { where: view.location })}</p>}
          {view.problem && (
            <p role="status" className="text-sm text-warn">
              {tStudio("local.problem", { problem: view.problem })}
            </p>
          )}
        </>
      )}
      {(view.files?.length ?? 0) > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer font-semibold text-accent-strong">{tStudio("local.files")}</summary>
          <ul className="mt-2 grid gap-1.5">
            {(view.files ?? []).map((f) => (
              <li key={f.name} className="grid gap-0.5 rounded-control border border-hairline p-2.5">
                <span className="font-semibold break-all">{f.name}</span>
                <span className="text-[0.8125rem] text-ink-muted tabular-nums">
                  {f.role} · {bytes(f.size)} · {f.licence}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {running && (
        <div className="grid gap-1.5">
          <progress className="h-2 w-full accent-[var(--accent-strong)]" max={total || 1} value={done} aria-label={progress} />
          <p role="status" className="text-sm tabular-nums">
            {progress}
          </p>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-err">
          {error}
        </p>
      )}
      {known && view.supported !== false && (
        <div className="flex flex-wrap items-center gap-2">
          {running ? (
            <Button type="button" variant="glass" size="sm" onClick={cancel}>
              {tStudio("local.cancel")}
            </Button>
          ) : view.installed ? (
            confirm ? (
              <>
                <span className="w-full text-sm font-semibold">{tStudio("local.removeConfirm", { disk: bytes(view.disk_bytes) })}</span>
                <Button type="button" variant="danger" size="sm" loading={busy === "remove"} onClick={remove}>
                  <Trash2 aria-hidden className="size-4" /> {tStudio("local.remove")}
                </Button>
                <Button type="button" variant="glass" size="sm" onClick={() => setConfirm(false)}>
                  {tStudio("item.keep")}
                </Button>
              </>
            ) : (
              <>
                <Button type="button" variant="glass" size="sm" loading={busy === "verify"} onClick={verify}>
                  <ShieldCheck aria-hidden className="size-4" /> {tStudio("local.verify")}
                </Button>
                <Button type="button" variant="danger" size="sm" onClick={() => setConfirm(true)}>
                  <Trash2 aria-hidden className="size-4" /> {tStudio("local.remove")}
                </Button>
              </>
            )
          ) : (
            <Button type="button" size="sm" loading={busy === "install"} disabled={short} onClick={install}>
              <Download aria-hidden className="size-4" /> {tStudio("local.install")}
            </Button>
          )}
        </div>
      )}
    </Section>
  );
}
