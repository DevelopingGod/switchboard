/**
 * The one clock every fixture date comes from (M4.5a-2).
 *
 * The fixture server's sample data used to mix two clocks: the jobs and metrics fixtures carried fixed
 * dates, while the chat sidebar's recent threads were dated from the real `new Date()`. The visual specs
 * freeze the *page* clock, so as the real calendar moved past those fixed dates the sidebar's
 * Today / Yesterday / Previous-7-days groups drifted against a frozen page and the `jobs-board` baselines
 * started failing on a clean `main` (found 2026-11-27).
 *
 * So every fixture instant is declared here and nowhere else, and the specs set the page clock from the
 * same constants. `PORTAL_FIXTURE_NOW` moves all of them together, which is how the baselines are proved
 * to be calendar-independent: run the visual specs with it (and the page clock) set months ahead and the
 * same baselines must still match.
 */

/** The fixture server's "now" for the jobs board, the job pages and the chat sidebar. */
export const FIXTURE_NOW = new Date(process.env.PORTAL_FIXTURE_NOW ?? "2026-11-20T10:00:00Z");

/** Metrics' own "now": its fixtures count back from the end of this day, one day after FIXTURE_NOW. */
export const METRICS_NOW = new Date(FIXTURE_NOW.getTime() + 26 * 3600_000);

/** The day the job fixtures' first event happens, 09:00 UTC on FIXTURE_NOW's day. */
export const JOBS_T0 = Date.parse(`${iso(FIXTURE_NOW)}T09:00:00Z`);

/** `YYYY-MM-DD` of an instant, in UTC. */
export function iso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

/**
 * A fixture timestamp relative to FIXTURE_NOW's local day, so the chat sidebar's date groups are the same
 * on every run: `day(0)` is today, `day(-1)` yesterday.
 */
export function day(offset: number, hour = 9, minute = 0): string {
  const d = new Date(FIXTURE_NOW);
  d.setHours(hour, minute, 0, 0);
  d.setDate(d.getDate() + offset);
  return d.toISOString();
}

/**
 * "Now" for anything the fixture server creates while a test runs (a sent message, an approved job).
 * The page clock is frozen at `FIXTURE_NOW`, so dating new rows from the real calendar made them render
 * as the future ("in 8 days") and pushed threads into the wrong sidebar group. Nothing in the fixture
 * server reads the real clock (there is a unit test for that).
 */
export function nowIso(): string {
  return FIXTURE_NOW.toISOString();
}
