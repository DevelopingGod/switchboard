import AxeBuilder from "@axe-core/playwright";
import { test, expect, type Page } from "@playwright/test";
import { urls } from "../playwright.config";
import { ready } from "./helpers";

/**
 * M4.5a-2: private projects (ADR 0020). The switch is in Settings → Projects, off by default, and
 * turning it on while cloud jobs are live lists them and asks first. The rule itself lives in the
 * router (services/router/tests/test_private_projects.py); this covers what the owner sees.
 */

// Turning Private on genuinely ends the project's live jobs, which other specs run against — so these
// use their own fixture server. Its state lasts the whole run, so they read as one story, in order,
// rather than pretending to be separate.
test.describe.configure({ mode: "serial" });

const M = urls.private;

const projectCard = (page: Page, name: string) => page.getByRole("listitem").filter({ hasText: name }).first();
const privateSwitch = (page: Page, name: string) =>
  projectCard(page, name).getByRole("switch", { name: "Private project" });

test.describe("private projects", () => {
  test("is off by default and explains what it changes", async ({ page }) => {
    await page.goto(`${urls.main}/settings/projects`);
    await ready(page);
    await expect(privateSwitch(page, "notes-app")).toHaveAttribute("aria-checked", "false");
    await expect(projectCard(page, "notes-app")).toContainText("stays on this machine");
  });

  test("turning it on lists the live cloud jobs and does nothing until you confirm", async ({ page }) => {
    await page.goto(`${M}/settings/projects`);
    await ready(page);
    const card = projectCard(page, "notes-app");
    await privateSwitch(page, "notes-app").click();

    const ask = card.getByRole("alertdialog");
    await expect(ask).toContainText("running on a cloud agent");
    await expect(ask.getByRole("listitem").first()).toContainText("#");
    await expect(privateSwitch(page, "notes-app")).toHaveAttribute("aria-checked", "false"); // not yet

    await ask.getByRole("button", { name: "Cancel" }).click();
    await expect(ask).toBeHidden();
    await page.reload();
    await ready(page);
    await expect(privateSwitch(page, "notes-app")).toHaveAttribute("aria-checked", "false");
  });

  test("no serious or critical axe violations on the switch and its question", async ({ page }) => {
    await page.goto(`${M}/settings/projects`);
    await ready(page);
    await privateSwitch(page, "notes-app").click();
    await expect(projectCard(page, "notes-app").getByRole("alertdialog")).toBeVisible();
    for (const scheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme: scheme });
      const results = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
        .include("main")
        .analyze();
      const bad = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
      expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
    }
  });

  test("confirming ends those jobs and the project stays private across a reload", async ({ page }) => {
    await page.goto(`${M}/settings/projects`);
    await ready(page);
    const card = projectCard(page, "notes-app");
    await privateSwitch(page, "notes-app").click();
    const ask = card.getByRole("alertdialog");
    await expect(ask.getByRole("listitem").first()).toBeVisible();
    const listed = (await ask.getByRole("listitem").allInnerTexts())
      .map((t) => Number(/#(\d+)/.exec(t)?.[1]))
      .filter((n) => Number.isInteger(n));
    expect(listed.length).toBeGreaterThan(0);

    await ask.getByRole("button", { name: "Turn Private on" }).click();
    await expect(privateSwitch(page, "notes-app")).toHaveAttribute("aria-checked", "true");
    // A local agent is set up, so the switch does not warn that the project can run nothing.
    await expect(card).not.toContainText("No local agent is set up yet");

    await page.reload();
    await ready(page);
    await expect(privateSwitch(page, "notes-app")).toHaveAttribute("aria-checked", "true");

    // Each job it named has stopped or come back to you; none is still running.
    for (const id of listed) {
      await page.goto(`${M}/jobs/${id}`);
      await ready(page);
      await expect(page.getByRole("main")).not.toContainText("Running");
    }
  });

  test("the local agent is offered, labelled weak, and capped", async ({ page }) => {
    await page.goto(`${urls.main}/jobs/agents`);
    await ready(page);
    const card = page.getByRole("listitem").filter({ hasText: "OpenCode (local model)" }).first();
    await expect(card).toContainText("Small local models are weak agents");
    await expect(card).toContainText("read the diff before you approve it");
    // M4.5a-3: what the kernel enforces, stated without overclaiming (it can still read your files).
    await expect(card).toContainText("can reach LiteLLM for model calls and nothing else");
    await expect(card).toContainText("It can still read your files");
  });

  test("hiring it repeats the warning and offers no autonomy above the cap", async ({ page }) => {
    await page.goto(`${M}/jobs/agents`);
    await ready(page);
    await page.getByRole("button", { name: /Hire/ }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("radio", { name: /OpenCode \(local model\)/ }).check();
    await expect(dialog.getByRole("note")).toContainText("Small local models are weak agents");
    await expect(dialog).toContainText("can reach LiteLLM for model calls and nothing else");
    // the autonomy dial offers nothing above the cap, and says why
    await expect(dialog).toContainText("capped at autonomy 1");
    await expect(dialog).toContainText("Settings → Local models");
    const dial = dialog.getByRole("slider", { name: /autonomy/i });
    await expect(dial).toHaveAttribute("aria-valuemax", "1");
  });

  test("a project with nothing that would run switches straight away, and off again", async ({ page }) => {
    // mathutils' only live job sits at a gate: it cannot run until you approve it, and the check before
    // every run launch refuses it then — so the switch has nothing to ask about.
    await page.goto(`${M}/settings/projects`);
    await ready(page);
    const sw = () => privateSwitch(page, "mathutils");
    await expect(sw()).toHaveAttribute("aria-checked", "false"); // untouched by the tests above
    await sw().click();
    await expect(projectCard(page, "mathutils").getByRole("alertdialog")).toBeHidden(); // nothing to ask
    await expect(sw()).toHaveAttribute("aria-checked", "true");
    await page.reload();
    await ready(page);
    await expect(sw()).toHaveAttribute("aria-checked", "true");
  });
});
