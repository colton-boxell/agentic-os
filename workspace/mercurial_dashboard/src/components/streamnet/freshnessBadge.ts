// Pure classification for the per-source freshness indicators (Task 11), kept
// out of the .tsx per this directory's layeredLayout.ts + bluePaths.ts pattern.
//
// server/streamnet.mjs::buildFreshness reports one entry per external source
// it reads. These sources update on very different cadences, so a single
// staleness threshold would misreport the weekly sources as constantly stale
// (or the continuous ones as never stale). Thresholds are 2x the known cron
// cadence for scheduled sources, a short window for continuously-updated ones:
//
//  - manifest, bus: agent/manifest activity is effectively continuous
//    (no cron backing it) — 1h threshold catches a genuinely quiet system.
//  - finance, crm: system/scripts/crm.py + the finance ledger regenerate on
//    the weekly Sun 18:30 MT cron — 14d threshold (2x the 7d cadence).
//  - ga4_weekly: ga4_<date>.json snapshots regenerate on the weekly Sun 08:30
//    MT cron — same 14d threshold.
//  - daily_views: daily_views_latest.json refreshes every morning from
//    brief_body.py — 1 day threshold (2x the daily cadence), distinct from
//    ga4_weekly since the two files update on unrelated schedules.
//
// `stale: true` (server/finance.mjs's regenerationFailed latch) is a distinct
// "stuck" state: the data will never refresh until the bridge process
// restarts, unlike "stale" which just means the next scheduled run hasn't
// landed yet.

export type FreshnessState = 'fresh' | 'stale' | 'stuck';

/** Matches one entry of server/streamnet.mjs::buildFreshness's return array. */
export interface FreshnessEntry {
  source: string;
  generatedAt: string | null;
  ageSeconds: number | null;
  stale?: boolean;
}

export interface ClassifiedFreshness extends FreshnessEntry {
  state: FreshnessState;
  thresholdSeconds: number;
}

const HOUR = 60 * 60;
const DAY = 24 * HOUR;

const CONTINUOUS_THRESHOLD = 1 * HOUR;
const DAILY_THRESHOLD = 2 * DAY; // 2x the daily brief_body.py cadence
const WEEKLY_THRESHOLD = 14 * DAY; // 2x the 7-day Sunday cron cadence

/** Per-source thresholds; sources not listed fall back to the weekly cadence. */
const THRESHOLDS: Record<string, number> = {
  manifest: CONTINUOUS_THRESHOLD,
  bus: CONTINUOUS_THRESHOLD,
  finance: WEEKLY_THRESHOLD,
  crm: WEEKLY_THRESHOLD,
  ga4_weekly: WEEKLY_THRESHOLD,
  daily_views: DAILY_THRESHOLD,
};

export function thresholdFor(source: string): number {
  return THRESHOLDS[source] ?? WEEKLY_THRESHOLD;
}

/** `stale: true` (regenerationFailed latch) always wins — it's "stuck", not "old". */
export function classifyFreshness(entry: FreshnessEntry): ClassifiedFreshness {
  const thresholdSeconds = thresholdFor(entry.source);
  if (entry.stale) {
    return { ...entry, state: 'stuck', thresholdSeconds };
  }
  const state: FreshnessState =
    entry.ageSeconds == null || entry.ageSeconds > thresholdSeconds ? 'stale' : 'fresh';
  return { ...entry, state, thresholdSeconds };
}

export function classifyFreshnessList(entries: FreshnessEntry[]): ClassifiedFreshness[] {
  return entries.map(classifyFreshness);
}
