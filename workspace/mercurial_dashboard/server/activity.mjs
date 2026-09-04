/**
 * activity.mjs — pure logic for the /api/activity endpoint (agents tab
 * "activity" mode). Reads system/logs/events.jsonl once and derives three
 * views the frontend can render without shipping the raw 35k-line file:
 *   - heatmap: run_start count per (date, hour) bucket, last HEATMAP_DAYS
 *   - runs: paired run_start/run_end for the last SWIMLANE_HOURS, capped
 *   - agentStats: per-agent run count / error rate / median duration
 *     over STATS_DAYS, plus lastRunTs for a schedule-vs-reality read
 */

import { readFile } from 'node:fs/promises';
import { parseEventLine } from './events.mjs';

const HEATMAP_DAYS = 14;
const SWIMLANE_HOURS = 24;
const STATS_DAYS = 7;
const MAX_RUNS = 500;

function median(nums) {
  if (nums.length === 0) return null;
  const s = [...nums].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

/**
 * @param {string} eventsPath  absolute path to events.jsonl
 * @param {number} nowMs
 */
export async function buildActivity(eventsPath, nowMs) {
  const raw = await readFile(eventsPath, 'utf8');
  const heatmapCutoff = nowMs - HEATMAP_DAYS * 86_400_000;
  const swimlaneCutoff = nowMs - SWIMLANE_HOURS * 3_600_000;
  const statsCutoff = nowMs - STATS_DAYS * 86_400_000;

  const heatmapBuckets = new Map(); // "YYYY-MM-DD:H" -> count
  const open = new Map(); // run_id -> { agent, startedAtMs }
  const runs = [];
  const perAgent = new Map(); // agent -> { count, errors, durations[], lastRunTs }

  const touchAgent = (agent) => {
    let s = perAgent.get(agent);
    if (!s) {
      s = { count: 0, errors: 0, durations: [], lastRunTs: null };
      perAgent.set(agent, s);
    }
    return s;
  };

  for (const line of raw.split('\n')) {
    const e = parseEventLine(line);
    if (!e || typeof e.agent !== 'string' || typeof e.ts !== 'string') continue;
    const ms = Date.parse(e.ts);
    if (Number.isNaN(ms)) continue;

    if (e.op === 'run_start') {
      if (ms >= heatmapCutoff) {
        const d = new Date(ms);
        const key = `${d.toISOString().slice(0, 10)}:${d.getHours()}`;
        heatmapBuckets.set(key, (heatmapBuckets.get(key) ?? 0) + 1);
      }
      open.set(e.run_id, { agent: e.agent, startedAtMs: ms });
    } else if (e.op === 'run_end') {
      const start = open.get(e.run_id);
      open.delete(e.run_id);
      if (!start) continue;

      if (ms >= statsCutoff) {
        const s = touchAgent(start.agent);
        s.count += 1;
        if (e.outcome === 'error') s.errors += 1;
        s.durations.push((ms - start.startedAtMs) / 1000);
        if (!s.lastRunTs || e.ts > s.lastRunTs) s.lastRunTs = e.ts;
      }

      if (start.startedAtMs >= swimlaneCutoff) {
        runs.push({
          runId: e.run_id,
          agent: start.agent,
          start: new Date(start.startedAtMs).toISOString(),
          end: e.ts,
          durationS: (ms - start.startedAtMs) / 1000,
          outcome: e.outcome ?? 'ok',
        });
      }
    }
  }

  runs.sort((a, b) => a.start.localeCompare(b.start));
  const trimmedRuns = runs.length > MAX_RUNS ? runs.slice(runs.length - MAX_RUNS) : runs;

  const heatmap = [...heatmapBuckets.entries()].map(([key, count]) => {
    const [date, hour] = key.split(':');
    return { date, hour: Number(hour), count };
  });

  const agentStats = [...perAgent.entries()]
    .map(([agent, s]) => ({
      agent,
      runCount: s.count,
      errorRate: s.count ? s.errors / s.count : 0,
      medianDurationS: median(s.durations),
      lastRunTs: s.lastRunTs,
    }))
    .sort((a, b) => b.runCount - a.runCount);

  return {
    generatedAt: new Date(nowMs).toISOString(),
    heatmapDays: HEATMAP_DAYS,
    swimlaneHours: SWIMLANE_HOURS,
    statsDays: STATS_DAYS,
    heatmap,
    runs: trimmedRuns,
    agentStats,
  };
}
