import { forbidden, sameSiteRead } from "@/lib/server/guard";
import { image } from "@/lib/server/media";

export const dynamic = "force-dynamic";

/** A Studio image's full file (?download=1 to save it). */
export async function GET(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  if (!sameSiteRead(req)) return forbidden();
  if (!/^[1-9]\d{0,15}$/.test(id)) return new Response(null, { status: 404 });
  return image(Number(id), "file", new URL(req.url).searchParams.get("download") === "1");
}
