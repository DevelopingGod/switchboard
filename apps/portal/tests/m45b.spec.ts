import AxeBuilder from "@axe-core/playwright";
import { test, expect, type Page } from "@playwright/test";
import { urls } from "../playwright.config";
import { ready } from "./helpers";

/**
 * M4.5b: workflow routing and honest results. Each OpenSpec step on its own agent (Settings → Projects, the New
 * job preview, "Why this?" on the job page), Switchboard's own test run next to the agent's claim at the diff
 * review, the proposal card at the propose gate, and the "Propose a change" chip in chat. Fixture data.
 */

async function axe(page: Page, scope?: string) {
  for (const scheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: scheme });
    const b = new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]);
    if (scope) b.include(scope);
    const results = await b.analyze();
    const bad = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  }
}

const projectCard = (page: Page, name: string) => page.getByRole("article", { name });

test.describe("Settings → Projects", () => {
  test("a test command is suggested, confirmed, and network stays off unless turned on", async ({ page }) => {
    await page.goto(`${urls.mutating}/settings/projects`);
    await ready(page);
    const card = projectCard(page, "notes-app");
    const tests = card.getByRole("region", { name: "Tests" });
    await expect(tests).toContainText("No test command: Switchboard won't run the tests.");
    await expect(tests).toContainText("Suggested: npm test — package.json has a test script");
    await tests.getByRole("button", { name: "Use this" }).click();
    await expect(tests.getByLabel("Test command")).toHaveValue("npm test");
    await expect(tests).not.toContainText("Suggested:");
    // no shell: pipes and && are refused with what to do instead
    await tests.getByLabel("Test command").fill("npm test && npm run deploy");
    await tests.getByRole("button", { name: "Save" }).click();
    await expect(tests.getByRole("alert")).toContainText("Use one command, without pipes");
    const net = tests.getByRole("switch", { name: "Tests may use the network" });
    await expect(net).not.toBeChecked();
    await expect(tests).toContainText("Off: tests run with no network.");
    await net.click();
    await expect(net).toBeChecked();
    await expect(tests).toContainText("On: tests can reach the internet.");
    await net.click();
    await expect(net).not.toBeChecked();
    await axe(page, "main");
  });

  test("each OpenSpec step: Auto names its role list in order, or pin an agent", async ({ page }) => {
    await page.goto(`${urls.mutating}/settings/projects`);
    await ready(page);
    const steps = projectCard(page, "mathutils").getByTestId("step-routes");
    await expect(steps).toContainText("Agent for each step");
    const apply = steps.getByLabel("Apply");
    await expect(apply.locator("option").first()).toHaveText("Auto — coder: Claude Code → OpenCode");
    await expect(steps.getByLabel("Propose").locator("option").first()).toHaveText("Auto — planner: Claude Code → OpenCode");
    await apply.selectOption({ label: "OpenCode" });
    await expect(apply).toHaveValue("opencode");
    await page.reload();
    await ready(page);
    await expect(projectCard(page, "mathutils").getByTestId("step-routes").getByLabel("Apply")).toHaveValue("opencode");
    await projectCard(page, "mathutils").getByTestId("step-routes").getByLabel("Apply").selectOption("auto");
    await expect(projectCard(page, "mathutils").getByTestId("step-routes").getByLabel("Apply")).toHaveValue("auto");
  });
});

test.describe("jobs", () => {
  test("the diff review shows Switchboard's run next to the agent's claim, and the mismatch", async ({ page }) => {
    await page.goto("/jobs/28");
    await ready(page);
    const result = page.getByTestId("test-result");
    await expect(result).toContainText("Apply said:");
    await expect(result).toContainText("All 6 tests pass after the rename.");
    await expect(result).toContainText("Switchboard ran python3 -m unittest:");
    await expect(result).toContainText("failed · 1 failed, 5 passed of 6");
    await expect(result).toContainText("The agent's words don't match Switchboard's run.");
    await expect(result).toContainText("This never approves or rejects the job: you decide.");
    await expect(result).toContainText("Ran in a locked-down copy: no network.");
    await expect(result).toHaveClass(/border-warn/);
    await result.getByText("Output (last lines)").click();
    await expect(result).toContainText("ModuleNotFoundError: No module named 'settings'");
    // both decisions stay yours
    await expect(page.getByRole("button", { name: "Approve and commit" })).toBeEnabled();
    await expect(page.getByRole("button", { name: "Reject" })).toBeEnabled();
    await axe(page, "main");
  });

  test("'Why this?' names each step's role list, in order, and what happened down it", async ({ page }) => {
    await page.goto("/jobs/28");
    await ready(page);
    const phases = page.getByTestId("job-phases");
    await expect(phases).toContainText("Propose: Claude Code");
    await expect(phases).toContainText("Apply: OpenCode");
    const why = phases.getByText("Why this?").nth(1);
    await why.click();
    await expect(phases).toContainText("coder: Codex → Claude Code → OpenCode;");
    await expect(phases).toContainText("Claude Code skipped (Claude's 5-hour window is at 91%), OpenCode was available.");
    await expect(phases).toContainText("Set in config/packs.yaml (roles.coder).");
    await page.getByRole("tab", { name: "Timeline" }).click();
    await expect(page.getByRole("tabpanel")).toContainText("Apply step went to OpenCode.");
    await expect(page.getByRole("tabpanel")).toContainText("Switchboard's test run: failed, which isn't what the agent said.");
  });

  test("New job preview lists each step's agent; the proposal card waits at the propose gate", async ({ page }) => {
    // Its own server: a new job waiting for review changes the counts other tests watch.
    await page.goto(`${urls.settings}/jobs`);
    await ready(page);
    await page.getByRole("button", { name: "New job" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Task").fill("Rename the settings module to config");
    await dialog.getByLabel("Workflow").selectOption({ label: "OpenSpec: propose → apply → archive" });
    await expect(dialog.getByRole("group", { name: "Agents" })).toHaveCount(0);
    await dialog.getByRole("button", { name: /Review/ }).click();
    const phases = dialog.getByTestId("preview-phases");
    await expect(phases).toContainText("Propose: Claude Code");
    await expect(phases).toContainText("Apply: OpenCode");
    await expect(phases).toContainText("planner: Claude Code → Codex → OpenCode");
    await expect(dialog).toContainText("Then Switchboard runs the project's tests itself (python3 -m unittest)");
    await expect(dialog.getByRole("link", { name: "Change in Settings → Projects" })).toBeVisible();
    await axe(page, '[role="dialog"]');
    await dialog.getByRole("button", { name: /Start/ }).click();
    await page.waitForURL(/\/jobs\/\d+$/);
    await expect(page.getByRole("heading", { name: "Review this step" })).toBeVisible();
    const card = page.getByTestId("proposal-card");
    await expect(card).toContainText("add-multiply");
    await expect(card).toContainText("The module is called `settings` but holds configuration");
    await expect(card).toContainText("2 of 3 done");
    await expect(card.getByRole("listitem").filter({ hasText: "2.1 Add the settings shim" })).toContainText("To do:");
    await card.getByText("specs/config/spec.md").click();
    await expect(card).toContainText("The project SHALL expose its defaults from");
    await expect(page.getByRole("tab", { name: "Proposal" })).toBeVisible();
    await axe(page, "main");
  });
});

test.describe("chat", () => {
  test("'Propose a change' appears with text and opens the New job preview with the workflow chosen", async ({ page }) => {
    await page.goto(`${urls.settings}/chat`);
    await ready(page);
    const chip = page.getByRole("button", { name: "Propose a change" });
    await expect(chip).toHaveCount(0); // nothing to propose yet
    await page.getByLabel("Message").fill("Add a function power(a, b) with tests");
    await expect(chip).toBeEnabled();
    await chip.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByLabel("Task")).toHaveValue("Add a function power(a, b) with tests");
    await expect(dialog.getByLabel("Workflow")).toHaveValue("openspec.change");
    await dialog.getByRole("button", { name: /Review/ }).click();
    await expect(dialog.getByTestId("preview-phases")).toContainText("Propose: Claude Code");
    await dialog.getByRole("button", { name: /Start/ }).click();
    await page.waitForURL(/\/jobs\/\d+$/);
    await expect(page.getByRole("heading", { name: "Review this step" })).toBeVisible();
  });

  test("a private chat shows the chip disabled, with the reason", async ({ page }) => {
    await page.goto(`${urls.settings}/chat`);
    await ready(page);
    await page.getByRole("switch", { name: "Private" }).click();
    await page.getByLabel("Message").fill("Add a function power(a, b)");
    const chip = page.getByRole("button", { name: "Propose a change" });
    await expect(chip).toBeDisabled();
    await expect(chip).toHaveAccessibleDescription("Private chats can't start jobs");
  });
});
