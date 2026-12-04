import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { urls } from "../playwright.config";
import { ready } from "./helpers";

/**
 * M5a Studio images: the plan line (who makes it, free left / cost, "Why this?"), private → local only, the
 * prompt policy, the gallery (paging, item dialog, delete), Settings → Studio and Settings → Local images.
 * Read-only checks use the main fixture server; anything that changes state runs serially on the mutating one.
 */

const form = (page: Page) => page.locator("form").filter({ has: page.getByRole("button", { name: "Generate" }) });

async function axe(page: Page, label: string, scope?: string) {
  const b = new AxeBuilder({ page });
  if (scope) b.include(scope);
  const r = await b.withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).analyze();
  const bad = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(bad, `${label}\n` + bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`).join("\n")).toEqual([]);
}

test.describe("read-only", () => {
  test("studio: models in groups with licence chips; unavailable ones say why", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    await expect(page.getByRole("heading", { level: 1, name: "Studio" })).toBeVisible();
    const models = page.getByRole("group", { name: "Model" });
    await expect(models.getByRole("radio", { name: /Auto/ })).toBeChecked();
    await expect(models.getByText("Licence: Apache-2.0")).toHaveCount(2);
    await expect(models.getByRole("radio", { name: /Grok Imagine 2.0/ })).toBeDisabled();
    await expect(models.getByText("Not available: xAI (Grok API) isn't connected").first()).toBeVisible();
    await expect(models.getByText("$0.04 / image")).toBeVisible();
  });

  test("studio: the plan shows the free amount and why, before Generate", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    await page.getByLabel("Describe the image").fill("A red fox in the snow");
    const plan = page.getByText(/^FLUX\.1 schnell · free · uses about 173 of today's 9,654 free neurons$/);
    await expect(plan).toBeVisible();
    await expect(page.getByText(/On Workers Paid, Cloudflare bills usage past the free amount\./)).toBeVisible();
    await page.getByText("Why this?").click();
    await expect(page.getByText("Skipped Grok Imagine: xAI (Grok API) isn't connected")).toBeVisible();
    // A non-square aspect: Cloudflare can't, so the local model makes it.
    await form(page).getByRole("radio", { name: "4:3" }).click();
    await expect(page.getByText(/· on this computer · nothing is sent anywhere$/)).toBeVisible();
    await expect(page.getByText("Skipped FLUX.1 schnell: can't make 4:3 (it makes square images only)")).toBeVisible();
  });

  test("studio: private (or a secret in the prompt) stays on this computer", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    await page.getByLabel("Describe the image").fill("A logo for sk-proj-abcdefghijklmnopqrstu");
    await page.getByText("Why this?").click();
    await expect(page.getByText("Your prompt looks like it contains a secret, so it stays on this computer.")).toBeVisible();
    await expect(page.getByText(/· on this computer · nothing is sent anywhere$/)).toBeVisible();
    await page.getByLabel("Describe the image").fill("A quiet harbour");
    await page.getByLabel(/Private: make it on this computer only/).check();
    await expect(page.getByText(/· on this computer · nothing is sent anywhere$/)).toBeVisible();
  });

  test("studio: gallery pages and opens an image", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    const gallery = page.getByRole("region", { name: "Gallery" });
    await expect(gallery.getByRole("listitem")).toHaveCount(24);
    await gallery.getByRole("button", { name: "Load more" }).click();
    await expect(gallery.getByRole("listitem")).toHaveCount(30);
    await expect(gallery.getByRole("button", { name: "Load more" })).toHaveCount(0);
    await gallery.getByRole("button", { name: /^Open image: / }).first().click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByRole("link", { name: "Download" })).toHaveAttribute("href", /\/api\/media\/\d+\/file\?download=1$/);
    await expect(dialog.getByText(/Cost: Free/)).toBeVisible();
    await axe(page, "studio item dialog", '[role="dialog"]');
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
  });

  test("studio: image proxy serves only images, same-site", async ({ request }) => {
    const ok = await request.get("/api/media/1/thumb");
    expect(ok.status()).toBe(200);
    expect(ok.headers()["content-type"]).toBe("image/png");
    expect(ok.headers()["content-security-policy"]).toContain("sandbox");
    expect(ok.headers()["x-content-type-options"]).toBe("nosniff");
    expect((await request.get("/api/media/abc/file")).status()).toBe(404);
    expect((await request.get("/api/media/99999/file")).status()).toBe(404);
    expect((await request.get("/api/media/1/file", { headers: { "sec-fetch-site": "cross-site" } })).status()).toBe(403);
  });

  test("settings: Studio caps and Local images with every file's licence", async ({ page }) => {
    await page.goto("/settings");
    await ready(page);
    const studio = page.getByRole("region", { name: "Studio" });
    await expect(studio.getByLabel("Allow paid image models")).not.toBeChecked();
    await expect(studio.getByLabel("Most per image (USD)")).toHaveValue("0.05");
    const local = page.getByRole("region", { name: "Local images" });
    await expect(local.getByText("Download: 5.59 GB. Space on disk after install: 5.92 GB. Free on that drive: 191.85 GB.")).toBeVisible();
    await local.getByText("Files and licences").click();
    await expect(local.getByText("text encoder (Qwen3-4B) · 2.21 GB · Apache-2.0")).toBeVisible();
    await expect(local.getByText(/runtime · .* · MIT/)).toBeVisible();
    await expect(local.getByRole("button", { name: "Remove" })).toBeVisible();
  });

  test("studio: axe clean in both themes", async ({ page }) => {
    for (const scheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto("/studio");
      await ready(page);
      await page.getByLabel("Describe the image").fill("A red fox in the snow");
      await page.getByText("Why this?").click();
      await axe(page, `studio ${scheme}`);
    }
  });
});

test.describe("changes state", () => {
  test.describe.configure({ mode: "serial" });
  test.use({ baseURL: urls.mutating });

  test("generate two free images, they lead the gallery", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    await page.getByLabel("Describe the image").fill("A paper boat on a pond");
    await form(page).getByRole("radio", { name: "2", exact: true }).click();
    await expect(page.getByText(/uses about 346 of today's/)).toBeVisible();
    await page.getByRole("button", { name: "Generate" }).click();
    await expect(page.getByText("2 image(s) ready")).toBeVisible();
    const gallery = page.getByRole("region", { name: "Gallery" });
    await expect(gallery.getByRole("button", { name: "Open image: A paper boat on a pond" })).toHaveCount(2);
    // The free amount left went down by what was used.
    await expect(page.getByText(/of today's 9,309 free neurons/)).toBeVisible();
  });

  test("the prompt policy refuses before any model", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    await page.getByLabel("Describe the image").fill("nude child");
    await page.getByRole("button", { name: "Generate" }).click();
    await expect(page.getByRole("alert").filter({ hasText: "Studio never makes sexual images involving minors" })).toBeVisible();
  });

  test("reuse prompt, then delete an image (asks first)", async ({ page }) => {
    await page.goto("/studio");
    await ready(page);
    const gallery = page.getByRole("region", { name: "Gallery" });
    const before = await gallery.getByRole("listitem").count();
    await gallery.getByRole("button", { name: /^Open image: / }).first().click();
    const dialog = page.getByRole("dialog");
    const prompt = (await dialog.locator("p").first().textContent()) ?? "";
    await dialog.getByRole("button", { name: "Reuse prompt" }).click();
    await expect(page.getByLabel("Describe the image")).toHaveValue(prompt);
    await gallery.getByRole("button", { name: /^Open image: / }).first().click();
    await dialog.getByRole("button", { name: "Delete" }).click();
    await expect(dialog.getByText("Delete this image? This can't be undone.")).toBeVisible();
    await dialog.getByRole("button", { name: "Delete" }).click();
    await expect(page.getByText("Image deleted")).toBeVisible();
    await expect(gallery.getByRole("listitem")).toHaveCount(before - 1);
  });

  test("settings: turn paid on and change the caps", async ({ page }) => {
    await page.goto("/settings#studio");
    await ready(page);
    const studio = page.getByRole("region", { name: "Studio" });
    await studio.getByLabel("Allow paid image models").check();
    await studio.getByLabel("Daily cap for images (USD, UTC day)").fill("2.5");
    await studio.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Studio settings saved")).toBeVisible();
    await page.reload();
    await expect(page.getByRole("region", { name: "Studio" }).getByLabel("Daily cap for images (USD, UTC day)")).toHaveValue("2.5");
    await studio.getByLabel("Most per image (USD)").fill("9");
    await studio.getByRole("button", { name: "Save" }).click();
    await expect(studio.getByRole("alert")).toHaveText("Enter amounts between 0 and 100.");
  });
});
