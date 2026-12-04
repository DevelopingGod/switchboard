"use server";

import { revalidatePath } from "next/cache";
import { routerGet, routerSend } from "@/lib/server/router";
import type { ActionResult } from "@/lib/router-types";
import type { GenerateInput, GenerateResult, LocalImageJob, LocalImageStatus, MediaPage, MediaPlan, StudioSettings } from "@/lib/media-types";

/** Studio images (M5a, ADR 0026). The router enforces everything again: policy, private, caps. */

const MODEL = /^(auto|[a-z0-9-]+\/[A-Za-z0-9._-]+)$/;
const ASPECT = /^\d{1,2}:\d{1,2}$/;

function clean(i: GenerateInput): GenerateInput | string {
  const prompt = String(i?.prompt ?? "").trim();
  if (!prompt) return "Describe the image first.";
  if (prompt.length > 2000) return "Keep the description under 2,000 characters.";
  const count = Number(i.count);
  if (!Number.isInteger(count) || count < 1 || count > 4) return "Pick 1 to 4 images.";
  if (!ASPECT.test(String(i.aspect)) || !MODEL.test(String(i.model))) return "Invalid value.";
  return { prompt, count, aspect: String(i.aspect), model: String(i.model), private: !!i.private };
}

const out = <T,>(r: { ok: true; data: T } | { ok: false; error: string; code?: string; detail?: string | null }): ActionResult<T> =>
  r.ok ? { ok: true, data: r.data } : { ok: false, error: r.error, code: r.code, detail: r.detail };

/** Who would make it, and what it costs or how much of today's free amount it uses. Nothing is generated. */
export async function planImage(input: GenerateInput): Promise<ActionResult<MediaPlan>> {
  const c = clean(input);
  if (typeof c === "string") return { ok: false, error: c };
  return out(await routerSend<MediaPlan>("POST", "/media/plan", c, 15_000));
}

/** Make the images. A local run can take minutes (the model loads each time), so the timeout is long. */
export async function generateImage(input: GenerateInput): Promise<ActionResult<GenerateResult>> {
  const c = clean(input);
  if (typeof c === "string") return { ok: false, error: c };
  const r = await routerSend<GenerateResult>("POST", "/media/generate", c, 660_000);
  revalidatePath("/studio");
  return out(r);
}

export async function deleteImage(id: number): Promise<ActionResult<{ id: number; removed: boolean }>> {
  if (!Number.isInteger(id) || id < 1) return { ok: false, error: "Invalid value." };
  const r = await routerSend<{ id: number; removed: boolean }>("DELETE", `/media/${id}`);
  revalidatePath("/studio");
  return out(r);
}

export async function loadMore(cursor: string): Promise<ActionResult<MediaPage>> {
  if (!/^[\w.:-]{1,80}$/.test(cursor)) return { ok: false, error: "Invalid value." };
  return out(await routerGet<MediaPage>(`/media?limit=24&cursor=${encodeURIComponent(cursor)}`));
}

export interface StudioPatch {
  paid_enabled?: boolean;
  max_image_usd?: number;
  daily_cap_usd?: number;
  local_size?: string;
}

/** Settings → Studio. */
export async function saveStudioSettings(p: StudioPatch): Promise<ActionResult<StudioSettings>> {
  const body: Record<string, unknown> = {};
  if (p.paid_enabled !== undefined) body.paid_enabled = !!p.paid_enabled;
  for (const [k, max] of [["max_image_usd", 5], ["daily_cap_usd", 100]] as const) {
    const v = p[k];
    if (v === undefined) continue;
    if (!(typeof v === "number" && Number.isFinite(v) && v >= 0 && v <= max)) return { ok: false, error: `Enter an amount from 0 to ${max}.` };
    body[k] = v;
  }
  if (p.local_size !== undefined) {
    if (!/^[a-z0-9-]{1,32}$/.test(p.local_size)) return { ok: false, error: "Invalid value." };
    body.local_size = p.local_size;
  }
  const r = await routerSend<StudioSettings>("PUT", "/media/settings", body);
  revalidatePath("/settings");
  revalidatePath("/studio");
  return out(r);
}

/** Settings → Local images. */
export async function localImages(verify = false): Promise<ActionResult<LocalImageStatus>> {
  return out(await routerGet<LocalImageStatus>(`/media/local${verify ? "?verify=1" : ""}`, verify ? 620_000 : 15_000));
}

export async function installLocalImages(): Promise<ActionResult<LocalImageJob>> {
  return out(await routerSend<LocalImageJob>("POST", "/media/local/install"));
}

export async function localImagesJob(id: string): Promise<ActionResult<LocalImageJob>> {
  if (!/^[\w-]{1,64}$/.test(id)) return { ok: false, error: "Invalid value." };
  const r = await routerGet<LocalImageJob>(`/media/local/jobs/${id}`);
  if (r.ok && r.data.state !== "running") {
    revalidatePath("/settings");
    revalidatePath("/studio");
  }
  return out(r);
}

export async function cancelLocalImagesJob(id: string): Promise<ActionResult<LocalImageJob>> {
  if (!/^[\w-]{1,64}$/.test(id)) return { ok: false, error: "Invalid value." };
  return out(await routerSend<LocalImageJob>("POST", `/media/local/jobs/${id}/cancel`));
}

export async function removeLocalImages(): Promise<ActionResult<{ removed: boolean }>> {
  const r = await routerSend<{ removed: boolean }>("POST", "/media/local/remove", undefined, 130_000);
  revalidatePath("/settings");
  revalidatePath("/studio");
  return out(r);
}
