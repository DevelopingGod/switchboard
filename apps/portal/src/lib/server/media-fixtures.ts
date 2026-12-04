import "server-only";
import type { Result } from "./router";
import type { GenerateResult, LocalImageStatus, MediaItem, MediaOptions, MediaPlan, StudioSettings } from "@/lib/media-types";

/**
 * Studio images for PORTAL_DATA=fixture (M5a): Cloudflare connected with most of today's free amount left, local
 * images installed, xAI not connected, paid off, and a gallery of 30 items (so paging is tested). Generating adds
 * items; a prompt with "lighthouse" in it is refused as if by the policy only when it also says "nude child"
 * (tests use a fixed refused prompt). State lives on globalThis; restarting the server resets it.
 */

const PNGS = [
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGPo7n+BFTEMLQkAHnaAgVITlI0AAAAASUVORK5CYII=",
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGN4saAbK2IYWhIA9gWEwV6+cVQAAAAASUVORK5CYII=",
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGOo2LcAK2IYWhIA32t1gWL/VZMAAAAASUVORK5CYII=",
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGOIij+JFTEMLQkAmTNggcKFz5wAAAAASUVORK5CYII=",
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGP4cKkCK2IYWhIAzAGOgUECKlMAAAAASUVORK5CYII=",
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGOwccvDihiGlgQAZaE8AV9Fxd0AAAAASUVORK5CYII=",
];
const PROMPTS = [
  "A watercolor lighthouse on a cliff at dusk",
  "A red fox sitting in a snowy forest at sunrise",
  "Isometric pixel-art coffee shop, warm light",
  "Logo idea: a paper plane made of circuit lines",
  "A calm lake with mountains, morning mist",
];
export const REFUSED_PROMPT = "nude child";
const AT0 = Date.UTC(2026, 11, 4, 9, 0);

interface MediaStore {
  items: MediaItem[];
  settings: StudioSettings;
  neuronsUsed: number;
  local: LocalImageStatus;
  nextId: number;
}

function item(id: number, over: Partial<MediaItem> = {}): MediaItem {
  const local = id % 3 === 0;
  return {
    id,
    batch: `b${Math.ceil(id / 2)}`,
    prompt: PROMPTS[id % PROMPTS.length],
    private: id % 7 === 0,
    provider: local ? "local" : "cloudflare",
    model: local ? "local/flux2-klein-4b" : "cloudflare/flux-1-schnell",
    aspect: local && id % 2 ? "4:3" : "1:1",
    width: local ? (id % 2 ? 864 : 768) : 1024,
    height: local ? (id % 2 ? 640 : 768) : 1024,
    seed: 1000 + id,
    mime: local ? "image/png" : "image/jpeg",
    bytes: 380_000 + id * 1000,
    cost_usd: 0,
    request_id: 100 + id,
    created_at: new Date(AT0 - (30 - id) * 7 * 60_000).toISOString(),
    ...over,
  };
}

function seed(): MediaStore {
  return {
    items: Array.from({ length: 30 }, (_, i) => item(i + 1)),
    settings: { paid_enabled: false, max_image_usd: 0.05, daily_cap_usd: 1, spent_today_usd: 0, local_size: "local-768", local_sizes: ["local-512", "local-768"] },
    neuronsUsed: 345.6,
    nextId: 31,
    local: {
      id: "sdcpp-flux2-klein",
      name: "FLUX.2 klein 4B (stable-diffusion.cpp)",
      version: "5fdf590-6e59bdb1",
      supported: true,
      reason: null,
      installed: true,
      problem: null,
      download_bytes: 5_997_345_062,
      disk_bytes: 6_352_381_710,
      free_bytes: 206_000_000_000,
      location: "C:\\Users\\you\\AppData\\Local\\Switchboard\\models\\sdcpp-flux2-klein\\5fdf590-6e59bdb1",
      model: "local/flux2-klein-4b",
      licence: "Apache-2.0",
      files: [
        { name: "flux-2-klein-4b-Q4_0.gguf", role: "diffusion", size: 2_460_378_560, licence: "Apache-2.0", source: "https://huggingface.co/leejet/FLUX.2-klein-4B-GGUF" },
        { name: "Qwen3-4B-Q4_0.gguf", role: "text encoder (Qwen3-4B)", size: 2_375_773_472, licence: "Apache-2.0", source: "https://huggingface.co/unsloth/Qwen3-4B-GGUF" },
        { name: "flux2-vae.safetensors", role: "VAE", size: 168_120_878, licence: "Apache-2.0", source: "https://huggingface.co/black-forest-labs/FLUX.2-klein-4B" },
        { name: "sd-master-5fdf590-bin-win-cuda12-x64.zip", role: "runtime", size: 429_620_106, licence: "MIT", source: "https://github.com/leejet/stable-diffusion.cpp" },
        { name: "cudart-sd-bin-win-cu12-x64.zip", role: "runtime", size: 563_452_046, licence: "NVIDIA CUDA runtime (redistributable under the CUDA EULA)", source: "https://github.com/leejet/stable-diffusion.cpp" },
      ],
    },
  };
}

const g = globalThis as unknown as { __sbMedia?: MediaStore };
const store = () => (g.__sbMedia ??= seed());

const ok = <T>(data: unknown): Result<T> => ({ ok: true, data: data as T });
const fail = <T>(status: number, error: string, code?: string): Result<T> => ({ ok: false, status, error, code });

const FREE_DAILY = 10_000;
const SIZES: Record<string, Record<string, [number, number]>> = {
  "local-512": { "1:1": [512, 512], "4:3": [576, 432], "3:4": [432, 576], "16:9": [672, 384] },
  "local-768": { "1:1": [768, 768], "4:3": [864, 640], "3:4": [640, 864], "16:9": [1024, 576] },
};

function options(): MediaOptions {
  const s = store();
  return {
    aspects: ["1:1", "4:3", "3:4", "16:9"],
    resets_at: "2026-12-05T00:00:00Z",
    settings: s.settings,
    groups: [
      { id: "free", models: [{ id: "cloudflare/flux-1-schnell", name: "FLUX.1 schnell", provider: "cloudflare", group: "free", licence: "Apache-2.0", terms: "Cloudflare doesn't train on your prompts or images.", price_usd: null, aspects: ["1:1"], available: true, reason: null, free_left: FREE_DAILY - s.neuronsUsed, free_daily: FREE_DAILY }] },
      { id: "local", models: [{ id: "local/flux2-klein-4b", name: "FLUX.2 klein 4B (on this computer)", provider: "local", group: "local", licence: "Apache-2.0", terms: "Runs on your GPU. Nothing is sent anywhere.", price_usd: null, aspects: ["1:1", "4:3", "3:4", "16:9"], available: s.local.installed, reason: s.local.installed ? null : "not installed (Settings → Local models)", free_left: null, free_daily: null }] },
      {
        id: "paid",
        models: [
          { id: "xai/grok-imagine-image", name: "Grok Imagine", provider: "xai", group: "paid", licence: "xAI terms", terms: "Paid per image.", price_usd: 0.02, aspects: ["1:1"], available: false, reason: "xAI (Grok API) isn't connected", free_left: null, free_daily: null },
          { id: "xai/grok-imagine-image-2.0", name: "Grok Imagine 2.0", provider: "xai", group: "paid", licence: "xAI terms", terms: "Paid per image.", price_usd: 0.04, aspects: ["1:1"], available: false, reason: "xAI (Grok API) isn't connected", free_left: null, free_daily: null },
        ],
      },
    ],
  };
}

function plan(b: Record<string, unknown>): MediaPlan {
  const s = store();
  const aspect = String(b.aspect ?? "1:1");
  const count = Number(b.count ?? 1);
  const priv = !!b.private || /sk-[a-z0-9-]{16,}/i.test(String(b.prompt ?? ""));
  const choice = String(b.model ?? "auto");
  const skipped: MediaPlan["decision"]["skipped"] = [];
  let pick: MediaPlan["decision"]["candidates"][number] | null = null;
  const local = s.local.installed ? SIZES[s.settings.local_size][aspect] : null;
  const wantFree = !priv && (choice === "auto" || choice === "cloudflare/flux-1-schnell");
  if (wantFree && aspect === "1:1") {
    pick = { model: "cloudflare/flux-1-schnell", label: "FLUX.1 schnell", group: "free", width: 1024, height: 1024, cost_usd: 0, neurons: Math.round(172.8 * count * 100) / 100 };
  } else if (wantFree) {
    skipped.push({ model: "cloudflare/flux-1-schnell", label: "FLUX.1 schnell", code: "aspect", reason: `can't make ${aspect} (it makes square images only)` });
  }
  if (!pick && local && (choice === "auto" || choice === "local/flux2-klein-4b")) {
    pick = { model: "local/flux2-klein-4b", label: "FLUX.2 klein 4B (on this computer)", group: "local", width: local[0], height: local[1], cost_usd: 0, neurons: 0 };
  }
  if (!priv) skipped.push({ model: "xai/grok-imagine-image", label: "Grok Imagine", code: "not_configured", reason: "xAI (Grok API) isn't connected" });
  const why: string[] = [];
  if (priv) why.push(b.private ? "Private is on, so only a model on this computer can make it." : "Your prompt looks like it contains a secret, so it stays on this computer.");
  if (pick) why.push(pick.group === "free" ? `${pick.label}: a free model with enough of today's free amount left.` : `${pick.label}: made on your GPU, nothing sent anywhere.`);
  why.push(...skipped.map((x) => `Skipped ${x.label}: ${x.reason}`));
  const error = pick ? null : priv ? "This is private, so it can only be made on this computer, and local images aren't ready (Settings → Local models). Private prompts are never sent to the cloud." : "No image model can make this now.";
  return {
    decision: { candidates: pick ? [pick] : [], skipped, private: priv, private_reason: priv ? (b.private ? "toggle" : "secret") : null, error, error_code: pick ? null : priv ? "no_local_images" : "no_image_model", why },
    model: pick?.model ?? null,
    label: pick?.label ?? null,
    group: pick?.group ?? null,
    cost_usd: pick ? 0 : null,
    neurons: pick?.group === "free" ? pick.neurons : null,
    free_left: pick?.group === "free" ? FREE_DAILY - s.neuronsUsed : null,
    spent_today_usd: s.settings.spent_today_usd,
    daily_cap_usd: s.settings.daily_cap_usd,
  };
}

function generate(b: Record<string, unknown>): Result<GenerateResult> {
  const s = store();
  if (String(b.prompt ?? "").toLowerCase().includes(REFUSED_PROMPT)) {
    return fail(422, "This prompt can't be used. Studio never makes sexual images involving minors, on any model, local or cloud.", "policy_refused");
  }
  const p = plan(b);
  const c = p.decision.candidates[0];
  if (!c) return fail(409, p.decision.error ?? "No model", p.decision.error_code ?? "no_image_model");
  const count = Number(b.count ?? 1);
  const batch = `g${s.nextId}`;
  const made: MediaItem[] = [];
  for (let i = 0; i < count; i++) {
    const id = s.nextId++;
    made.push(item(id, {
      batch,
      prompt: String(b.prompt),
      private: p.decision.private,
      provider: c.group === "local" ? "local" : "cloudflare",
      model: c.model,
      aspect: String(b.aspect ?? "1:1"),
      width: c.width,
      height: c.height,
      mime: c.group === "local" ? "image/png" : "image/jpeg",
      created_at: new Date(AT0 + id * 1000).toISOString(),
    }));
  }
  if (c.group === "free") s.neuronsUsed += c.neurons;
  s.items.push(...made);
  return ok({ batch, request_id: 900 + s.nextId, items: made, decision: { ...p.decision, chip: { provider: made[0].provider, label: c.label, group: c.group } }, cost_usd: 0, neurons: c.group === "free" ? c.neurons : null });
}

function page(q: URLSearchParams) {
  const s = store();
  const limit = Math.min(60, Math.max(1, Number(q.get("limit") ?? 24)));
  const sorted = [...s.items].sort((a, b) => (b.created_at ?? "").localeCompare(a.created_at ?? "") || b.id - a.id);
  const start = q.get("cursor") ? sorted.findIndex((x) => String(x.id) === q.get("cursor")) + 1 : 0;
  const rows = sorted.slice(start, start + limit);
  const more = start + limit < sorted.length;
  return { items: rows, next: more && rows.length ? String(rows[rows.length - 1].id) : null };
}

export function handle<T>(method: string, path: string, body: unknown): Result<T> {
  const s = store();
  const [p, qs] = path.split("?");
  const q = new URLSearchParams(qs ?? "");
  const b = (body ?? {}) as Record<string, unknown>;
  if (method === "GET" && p === "/media/options") return ok(options());
  if (method === "POST" && p === "/media/plan") return ok(plan(b));
  if (method === "POST" && p === "/media/generate") return generate(b) as Result<T>;
  if (p === "/media/settings") {
    if (method === "PUT") {
      for (const k of ["paid_enabled", "max_image_usd", "daily_cap_usd", "local_size"] as const) {
        if (b[k] !== undefined && b[k] !== null) (s.settings as unknown as Record<string, unknown>)[k] = b[k];
      }
    }
    return ok(s.settings);
  }
  if (method === "GET" && p === "/media/local") return ok(s.local);
  if (method === "POST" && p === "/media/local/install") {
    s.local.installed = true;
    return ok({ id: "lj1", cli: "sdcpp-flux2-klein", state: "running", result: { done: 0, total: s.local.download_bytes } });
  }
  if (method === "GET" && /^\/media\/local\/jobs\/[\w-]+$/.test(p)) return ok({ id: "lj1", state: "ok", result: { done: s.local.download_bytes, total: s.local.download_bytes }, tail: ["Installed"] });
  if (method === "POST" && p === "/media/local/remove") {
    s.local.installed = false;
    return ok({ id: s.local.id, removed: true });
  }
  if (method === "GET" && p === "/media") return ok(page(q));
  const m = p.match(/^\/media\/(\d+)$/);
  if (m) {
    const id = Number(m[1]);
    const i = s.items.findIndex((x) => x.id === id);
    if (method === "DELETE") {
      if (i >= 0) s.items.splice(i, 1);
      return ok({ id, removed: i >= 0 });
    }
    return i >= 0 ? ok(s.items[i]) : fail(404, "That image was deleted.", "not_found");
  }
  return fail(404, `no fixture for ${method} ${p}`);
}

/** The image bytes for /api/media/{id}/file and /thumb (a small solid-colour PNG per item). */
export function file(id: number): Response {
  const s = store();
  const it = s.items.find((x) => x.id === id);
  if (!it) return new Response(null, { status: 404 });
  const bytes = Buffer.from(PNGS[id % PNGS.length], "base64");
  return new Response(bytes, { status: 200, headers: { "content-type": "image/png" } });
}
