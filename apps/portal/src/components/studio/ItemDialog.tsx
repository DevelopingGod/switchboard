"use client";

import * as React from "react";
import { Download, RotateCcw, Trash2 } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { deleteImage } from "@/app/studio/actions";
import type { MediaItem, MediaModelOption } from "@/lib/media-types";
import { tStudio } from "@/i18n/studio";

/** One image: the full file, how it was made, and download / reuse prompt / delete. */
export default function ItemDialog({
  item,
  models,
  onClose,
  onDeleted,
  onReuse,
}: {
  item: MediaItem;
  models: MediaModelOption[];
  onClose: () => void;
  onDeleted: (id: number) => void;
  onReuse: (it: MediaItem) => void;
}) {
  const [confirm, setConfirm] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const name = models.find((m) => m.id === item.model)?.name ?? item.model;
  const when = item.created_at ? new Date(item.created_at).toLocaleString() : "";

  const remove = async () => {
    setBusy(true);
    const r = await deleteImage(item.id);
    setBusy(false);
    if (!r.ok) return setError(r.error);
    onDeleted(item.id);
  };

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="w-[min(94vw,48rem)]">
        <DialogTitle className="pr-8 font-display text-xl font-bold">{item.private ? tStudio("gallery.private") : tStudio("item.title")}</DialogTitle>
        {/* eslint-disable-next-line @next/next/no-img-element -- same-origin proxy */}
        <img
          src={`/api/media/${item.id}/file`}
          alt={item.prompt}
          width={item.width}
          height={item.height}
          className="h-auto max-h-[56vh] w-full rounded-control object-contain"
        />
        <DialogDescription className="text-sm">{item.prompt}</DialogDescription>
        <p className="text-[0.8125rem] text-ink-muted tabular-nums">
          {tStudio("item.made", { model: name, w: item.width, h: item.height, when })}
          {" · "}
          {tStudio("item.cost", { cost: item.cost_usd > 0 ? `$${item.cost_usd.toFixed(2)}` : tStudio("item.free") })}
          {item.seed != null && ` · ${tStudio("item.seed", { seed: item.seed })}`}
        </p>
        {error && (
          <p role="alert" className="text-sm text-err">
            {error}
          </p>
        )}
        {confirm ? (
          <div className="grid gap-3 rounded-control border border-err p-3">
            <p className="text-sm font-semibold">{tStudio("item.deleteConfirm")}</p>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="danger" size="sm" loading={busy} onClick={remove}>
                <Trash2 aria-hidden className="size-4" /> {tStudio("item.delete")}
              </Button>
              <Button type="button" variant="glass" size="sm" onClick={() => setConfirm(false)}>
                {tStudio("item.keep")}
              </Button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm">
              <a href={`/api/media/${item.id}/file?download=1`} download>
                <Download aria-hidden className="size-4" /> {tStudio("item.download")}
              </a>
            </Button>
            <Button type="button" variant="glass" size="sm" onClick={() => onReuse(item)}>
              <RotateCcw aria-hidden className="size-4" /> {tStudio("item.reuse")}
            </Button>
            <Button type="button" variant="danger" size="sm" onClick={() => setConfirm(true)}>
              <Trash2 aria-hidden className="size-4" /> {tStudio("item.delete")}
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
