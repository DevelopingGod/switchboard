import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { PlugZap } from "lucide-react";
import { EmptyState } from "@/components/kit/EmptyState";
import { GlassPanel } from "@/components/kit/GlassPanel";
import { StudioScreen } from "@/components/studio/StudioScreen";
import { routerGet } from "@/lib/server/router";
import type { MediaOptions, MediaPage } from "@/lib/media-types";
import { t } from "@/i18n/strings";
import { tStudio } from "@/i18n/studio";

export const metadata: Metadata = { title: tStudio("title") };

export default async function Page() {
  await connection();
  const [options, page] = await Promise.all([routerGet<MediaOptions>("/media/options"), routerGet<MediaPage>("/media?limit=24")]);
  return (
    <div className="mx-auto grid max-w-[72rem] gap-6">
      <header className="grid gap-3">
        <h1 className="display">{tStudio("title")}</h1>
        <p className="max-w-3xl text-lg text-ink-muted">{tStudio("intro")}</p>
      </header>
      {options.ok && page.ok ? (
        <StudioScreen options={options.data} initial={page.data} />
      ) : (
        <GlassPanel as="section" tone="strong">
          <EmptyState
            state="error"
            title={t("connections.routerDown")}
            body={`${options.ok ? (page.ok ? "" : page.error) : options.error} ${t("connections.routerDownHint")}`}
            icon={<PlugZap aria-hidden className="size-6" />}
            action={
              <Link href="/studio" className="font-semibold text-accent-strong underline underline-offset-4">
                {t("connections.refresh")}
              </Link>
            }
          />
        </GlassPanel>
      )}
    </div>
  );
}
