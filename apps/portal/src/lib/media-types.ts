/** Studio images (M5a): the router's /media API shapes. */

export type MediaGroup = "free" | "local" | "paid";

export interface MediaModelOption {
  id: string;
  name: string;
  provider: string;
  group: MediaGroup;
  licence: string;
  terms: string;
  price_usd: number | null;
  aspects: string[];
  available: boolean;
  reason: string | null;
  free_left: number | null;
  free_daily: number | null;
}

export interface StudioSettings {
  paid_enabled: boolean;
  max_image_usd: number;
  daily_cap_usd: number;
  spent_today_usd: number;
  local_size: string;
  local_sizes: string[];
}

export interface MediaOptions {
  aspects: string[];
  groups: { id: MediaGroup; models: MediaModelOption[] }[];
  settings: StudioSettings;
  resets_at: string;
}

export interface MediaSkip {
  model: string;
  label: string;
  code: string;
  reason: string;
}

export interface MediaDecision {
  candidates: { model: string; label: string; group: MediaGroup; width: number; height: number; cost_usd: number; neurons: number }[];
  skipped: MediaSkip[];
  private: boolean;
  private_reason: "toggle" | "secret" | null;
  error: string | null;
  error_code: string | null;
  why: string[];
}

export interface MediaPlan {
  decision: MediaDecision;
  model: string | null;
  label: string | null;
  group: MediaGroup | null;
  cost_usd: number | null;
  neurons: number | null;
  free_left: number | null;
  spent_today_usd: number;
  daily_cap_usd: number;
}

export interface MediaItem {
  id: number;
  batch: string;
  prompt: string;
  private: boolean;
  provider: string;
  model: string;
  aspect: string | null;
  width: number;
  height: number;
  seed: number | null;
  mime: string;
  bytes: number;
  cost_usd: number;
  request_id: number | null;
  created_at: string | null;
}

export interface MediaPage {
  items: MediaItem[];
  next: string | null;
}

export interface GenerateResult {
  batch: string;
  request_id: number;
  items: MediaItem[];
  decision: MediaDecision & { chip?: { provider: string; label: string; group: MediaGroup } };
  cost_usd: number;
  neurons: number | null;
}

export interface GenerateInput {
  prompt: string;
  aspect: string;
  count: number;
  model: string;
  private: boolean;
}

export interface LocalImageFile {
  name: string;
  role: string;
  size: number;
  licence: string;
  source: string;
}

/** hostprobe's view of the local image model. When hostprobe can't be asked, only id/installed/supported/reason
 * are set (the rest is missing), so every other field is optional. */
export interface LocalImageStatus {
  id: string;
  supported: boolean | null;
  reason: string | null;
  installed: boolean;
  name?: string;
  version?: string;
  problem?: string | null;
  download_bytes?: number;
  disk_bytes?: number;
  free_bytes?: number;
  location?: string | null;
  files?: LocalImageFile[];
  model?: string;
  licence?: string;
}

export interface LocalImageJob {
  id: string;
  state: "running" | "ok" | "failed" | "cancelled" | "timeout";
  result: { done?: number; total?: number } | null;
  tail?: string[];
}
