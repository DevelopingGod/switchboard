/**
 * README screenshots into docs/media/shot-<name>-{day,dusk}.webp (1000 px wide, WebP). Fixture data only:
 * no real key, chat or name. Shipped features only (every shot is a screen that exists today).
 *
 *   npm run build && PORTAL_DATA=fixture npx next start -H 127.0.0.1 -p 3215 &
 *   PORTAL_URL=http://127.0.0.1:3215 npm run screens:readme        (then stop the server: it sent one message)
 */
import { mkdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { chromium, type Page } from "@playwright/test";
import sharp from "sharp";

const BASE = process.env.PORTAL_URL ?? "http://127.0.0.1:3215";
const out = join(import.meta.dirname, "../../../docs/media");
mkdirSync(out, { recursive: true });
const SEED = "/chat?t=6f1c2a10-0000-4000-8000-000000000001";
const themes = { day: "light", dusk: "dark" } as const;

// The page clock comes from the same module the fixture server dates its data with, so a shot taken
// months from now looks the same as one taken today (M4.5a-2, src/lib/server/fixture-clock.ts).
import { FIXTURE_NOW as JOBS_NOW, METRICS_NOW } from "../src/lib/server/fixture-clock";

const shots: Record<string, { path: string; clock?: Date; act?: (p: Page) => Promise<void> }> = {
  home: { path: "/" },
  "chat-why": {
    path: SEED,
    act: async (p) => {
      await p.getByRole("button", { name: /Why this\? Routed to Google AI Studio/ }).click();
      await p.getByRole("dialog", { name: "Why this route?" }).waitFor();
    },
  },
  "chat-private": {
    path: "/chat",
    act: async (p) => {
      await p.getByRole("switch", { name: "Private" }).click();
      await p.getByLabel("Message").fill("Summarise my notes from this morning");
      await p.getByLabel("Message").press("Enter");
      await p.getByRole("button", { name: /Routed to Ollama/ }).waitFor();
    },
  },
  connections: { path: "/connections" },
  rules: {
    path: "/settings/rules",
    act: async (p) => {
      await p.addStyleTag({ content: 'section[aria-label="Save changes"]{display:none!important}' }); // sticky bar overlaps a card
      await p.getByLabel("Message to test").fill("Write a short LinkedIn post about my launch");
      await p.getByRole("button", { name: "Test routing" }).click();
      await p.getByRole("region", { name: "Decision" }).waitFor();
    },
  },
  // M4b: jobs and the fleet (fixture jobs, invented paths)
  "jobs-board": { path: "/jobs" },
  "job-plan": { path: "/jobs/30" },
  "job-diff": { path: "/jobs/28" },
  "job-run": {
    path: "/jobs",
    act: async (p) => {
      await p.getByRole("button", { name: "New job" }).click();
      const dlg = p.getByRole("dialog", { name: "New job" });
      await dlg.getByRole("textbox", { name: "Task" }).fill("Add a function multiply(a, b) with a unittest test, then run the tests.");
      await dlg.getByRole("button", { name: "Review" }).click();
      await dlg.getByRole("heading", { name: "What will happen" }).waitFor();
    },
  },
  agents: { path: "/jobs/agents", clock: JOBS_NOW },
  // M4.5a-2: Settings → Projects with the Private switch and the local agent's note.
  projects: {
    path: "/settings/projects",
    clock: JOBS_NOW,
    act: async (p) => {
      const sw = p.getByRole("switch", { name: "Private project" }).first();
      await sw.waitFor();
      // The switch is the point of the shot, so put it in frame rather than at the fold.
      await sw.evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 320));
      await p.waitForTimeout(250);
    },
  },
  // M6.5: a job waiting for a usage-limit reset, and Settings → Accounts (fixture data)
  "job-waiting": { path: "/jobs/31", clock: JOBS_NOW },
  accounts: {
    path: "/settings",
    clock: JOBS_NOW,
    act: async (p) => {
      await p.getByRole("region", { name: "Accounts" }).evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90));
    },
  },
  // M6: Metrics (fixture data)
  metrics: { path: "/metrics", clock: METRICS_NOW },
  "metrics-pro": {
    path: "/metrics",
    clock: METRICS_NOW,
    act: async (p) => {
      await p.getByRole("complementary", { name: "Sidebar" }).getByRole("radio", { name: "Pro" }).click();
      await p.getByRole("region", { name: "Budgets" }).getByRole("meter").first().waitFor();
      await p.getByRole("region", { name: "Free quotas" }).getByRole("meter").first().waitFor();
      await p.getByRole("region", { name: "Free quotas" }).evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90));
    },
  },
  // M2.5: an image and a PDF attached in chat (a chart drawn here, sample data), the answer from a vision model.
  "chat-attach": {
    path: "/chat",
    act: async (p) => {
      const bars = [1200, 1650, 2100, 3050, 3400].map((v, i) => `<rect x="${70 + i * 110}" y="${360 - v / 10}" width="70" height="${v / 10}" rx="6" fill="#8B8FE8"/><text x="${105 + i * 110}" y="390" font-size="20" text-anchor="middle" font-family="sans-serif" fill="#333">${["Jun", "Jul", "Aug", "Sep", "Oct"][i]}</text>`).join("");
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420"><rect width="640" height="420" fill="#fff"/><text x="30" y="40" font-size="24" font-family="sans-serif" font-weight="700" fill="#222">Requests per month</text>${bars}</svg>`;
      const png = await sharp(Buffer.from(svg)).png().toBuffer();
      const chooser = p.waitForEvent("filechooser");
      await p.getByRole("button", { name: /Attach files/ }).click();
      await (await chooser).setFiles([
        { name: "requests-chart.png", mimeType: "image/png", buffer: png },
        { name: "q3-report.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n% sample\n") },
      ]);
      await p.locator("[data-estimate]").waitFor();
      await p.getByLabel("Message").fill("What does this chart show?");
      await p.getByRole("button", { name: "Send" }).click();
      await p.getByRole("article", { name: "Assistant" }).last().getByText(/Free-tier models handled/).waitFor();
      await p.getByRole("img", { name: /Attached image/ }).evaluate((img: HTMLImageElement) => img.decode());
      await p.evaluate(() => window.scrollTo(0, 0));
    },
  },
  activity: { path: "/metrics/activity", clock: METRICS_NOW },
  // M4.5a: Connections → Workflow packs (fixture library: OpenSpec installed, graphify with an update, gstack refused)
  packs: {
    path: "/connections",
    act: async (p) => {
      await p.getByRole("region", { name: "Workflow packs" }).evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 70));
    },
  },
  // M4.5b: an OpenSpec job at the propose gate with its proposal card (started here, on the fixture server),
  // and the "Propose a change" chip in chat.
  "job-proposal": {
    path: "/jobs",
    clock: JOBS_NOW,
    act: async (p) => {
      await p.getByRole("button", { name: "New job" }).first().click();
      const dlg = p.getByRole("dialog");
      await dlg.getByLabel("Task").fill("Rename the settings module to config");
      await dlg.getByLabel("Workflow").selectOption({ label: "OpenSpec: propose → apply → archive" });
      await dlg.getByRole("button", { name: /Review/ }).click();
      await dlg.getByTestId("preview-phases").waitFor();
      await dlg.getByRole("button", { name: /Start/ }).click();
      await p.waitForURL(/\/jobs\/\d+/);
      const card = p.getByTestId("proposal-card");
      await card.getByText("2 of 3 done").waitFor();
      await p.getByRole("button", { name: "Dismiss notification" }).click(); // the "Job N started" toast
      await card.evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 220));
    },
  },
  "chat-chip": {
    path: "/chat",
    act: async (p) => {
      await p.getByLabel("Message").fill("Add a function power(a, b) to mathutils, with tests");
      await p.getByRole("button", { name: "Propose a change" }).waitFor();
    },
  },
  // M5a: Studio with a prompt typed, the plan line (free amount used) and "Why this?" open.
  studio: {
    path: "/studio",
    act: async (p) => {
      await p.getByLabel("Describe the image").fill("A watercolor lighthouse on a cliff at dusk");
      await p.getByText(/free · uses about/).waitFor();
      await p.getByText("Why this?").click();
      await p.getByText(/^Skipped Grok Imagine/).waitFor();
      await p.getByText("Why this?").evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 520));
    },
  },
  "wizard-goals": { path: "/welcome?step=2" },
  "wizard-connect": { path: "/welcome?step=3" },
};

const browser = await chromium.launch();
const only = process.argv.slice(2);
let total = 0;
for (const [name, { path, act, clock }] of Object.entries(shots)) {
  if (only.length && !only.includes(name)) continue;
  for (const [tname, theme] of Object.entries(themes)) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: "reduce", colorScheme: theme });
    const page = await ctx.newPage();
    if (clock) await page.clock.setFixedTime(clock);
    await page.goto(`${BASE}${path}${path.includes("?") ? "&" : "?"}theme=${theme}&nosplash`);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForLoadState("networkidle");
    await page.getByRole("region", { name: "Recent chats" }).getByRole("link").first().waitFor({ timeout: 4000 }).catch(() => {});
    await act?.(page);
    await page.waitForTimeout(500);
    const png = await page.screenshot();
    const file = join(out, `shot-${name}-${tname}.webp`);
    await sharp(png).resize({ width: 1000 }).webp({ quality: 78, effort: 6 }).toFile(file);
    const kb = statSync(file).size / 1024;
    total += kb;
    console.log(`shot-${name}-${tname}.webp  ${kb.toFixed(0)} KB`);
    await ctx.close();
  }
}
await browser.close();
console.log(`total ${(total / 1024).toFixed(2)} MB`);
