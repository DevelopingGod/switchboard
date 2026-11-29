import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { FIXTURE_NOW, JOBS_T0, METRICS_NOW, day, iso, nowIso } from "./fixture-clock";

/**
 * The fixture server must not read the real calendar (M4.5a-2).
 *
 * The `jobs-board` baselines started failing on a clean `main` because the chat fixtures were dated from
 * `new Date()` while the visual specs freeze the page clock: as the real date moved past the frozen one,
 * the sidebar's Today / Yesterday / Previous-7-days groups drifted. Every fixture instant now comes from
 * `fixture-clock.ts`; this test is what stops the next one creeping back in.
 */
const DIR = join(__dirname);
const REAL_CLOCK = /\bnew Date\(\s*\)|\bDate\.now\(\s*\)/;

describe("fixture clock", () => {
  it("is the only place in the fixture server that reads the real clock", () => {
    const offenders = readdirSync(DIR)
      .filter((f) => f.endsWith("-fixtures.ts") || f === "fixtures.ts")
      .flatMap((f) =>
        readFileSync(join(DIR, f), "utf8")
          .split("\n")
          .map((line, i) => ({ file: f, line: i + 1, text: line.trim() }))
          .filter(({ text }) => REAL_CLOCK.test(text) && !text.startsWith("*") && !text.startsWith("//")),
      );
    expect(
      offenders.map((o) => `${o.file}:${o.line} ${o.text}`),
      "use nowIso() / day() from fixture-clock.ts so visual baselines cannot drift with the calendar",
    ).toEqual([]);
  });

  it("derives every instant from one constant, so PORTAL_FIXTURE_NOW moves them together", () => {
    expect(iso(FIXTURE_NOW)).toBe(iso(new Date(JOBS_T0)));
    expect(METRICS_NOW.getTime()).toBe(FIXTURE_NOW.getTime() + 26 * 3600_000);
    expect(nowIso()).toBe(FIXTURE_NOW.toISOString());
    expect(day(0).slice(0, 10)).toBe(iso(FIXTURE_NOW));
    expect(Date.parse(day(0)) - Date.parse(day(-1))).toBe(24 * 3600_000);
  });
});
