import "server-only";
import { fixtureMode } from "./router";
import { INLINE_IMAGE_CSP } from "./attachments";
import * as fx from "./media-fixtures";

/**
 * Studio images (M5a) from the router to the browser. Only a raster image type is ever served, with a CSP that
 * allows nothing, a sandbox and nosniff (as for attachments, ADR 0016). Ids are numeric and never reused, so
 * the browser may cache them.
 */
const routerUrl = () => process.env.ROUTER_URL ?? "http://127.0.0.1:8100";
const IMAGE_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);

export async function image(id: number, kind: "file" | "thumb", download = false): Promise<Response> {
  let res: Response;
  if (fixtureMode()) {
    res = fx.file(id);
  } else {
    try {
      const q = download ? "?download=1" : "";
      res = await fetch(`${routerUrl()}/media/${id}/${kind}${q}`, { cache: "no-store", signal: AbortSignal.timeout(30_000) });
    } catch {
      return new Response("router unreachable", { status: 503 });
    }
  }
  if (!res.ok) return new Response(null, { status: res.status === 404 ? 404 : 502 });
  const type = (res.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
  if (!IMAGE_TYPES.has(type)) return new Response(null, { status: 502 });
  const ext = type === "image/jpeg" ? "jpg" : type.slice(6);
  return new Response(res.body, {
    status: 200,
    headers: {
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "private, max-age=86400",
      "Cross-Origin-Resource-Policy": "same-origin",
      "Content-Security-Policy": INLINE_IMAGE_CSP,
      "Content-Type": type,
      "Content-Disposition": `${download ? "attachment" : "inline"}; filename="switchboard-${id}.${ext}"`,
    },
  });
}
