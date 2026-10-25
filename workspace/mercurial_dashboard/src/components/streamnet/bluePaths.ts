// Pure data-shaping for the two blue overlay paths (Task 9), kept out of the
// .tsx per this directory's layeredLayout.ts + LayerNodes.tsx pattern.
//
//  - CRM path: one node per crm stage, in the order the backend's `crm` object
//    supplies them (server/streamnet.mjs builds it from crm.py's STAGE_ORDER,
//    so key order IS stage order — no second copy of that list here).
//  - Traffic path: sessions → pageviews → referrals, ending ON the pipeline
//    spine's `revenue` stage node, with the content gates as markers spaced
//    along it.
//
// Both paths distinguish two states that must not look alike:
//   missing = true  → the source file isn't there (ga4_latest.json absent,
//                     content_gates.json absent) — nothing is known.
//   missing = false → data read fine and the numbers are genuinely 0/stalled
//                     (today: all 87 CRM deals sit at `lead`).

import { INPUT_X, OUTPUT_X, type LaidOutNode } from './pipelineLayout';

/** Lanes sit outside the ±6 the layered columns use, so nothing overlaps. */
export const CRM_LANE_Y = -8.5;
export const TRAFFIC_LANE_Y = 8.5;

const MIN_SCALE = 0.22;
const MAX_SCALE = 0.75;

export interface PathNode {
  id: string;
  label: string;
  pos: [number, number, number];
  /** null only when the source data is missing entirely. */
  value: number | null;
  /** Point size; also drives lightness in the component. */
  scale: number;
}

export interface GateMarker {
  id: string;
  label: string;
  pos: [number, number, number];
  met: boolean;
}

export interface BluePath {
  nodes: PathNode[];
  missing: boolean;
}

export interface BluePathsData {
  crm: BluePath;
  traffic: BluePath & { gates: GateMarker[]; gatesMissing: boolean };
}

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

/** GA4 numbers come back as strings ("10"); everything else may be absent. */
function num(v: unknown): number | null {
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v);
  return null;
}

/** sqrt so a 87-vs-0 funnel still shows the small stages, not dots. */
function scaleFor(value: number | null, max: number): number {
  if (value == null || max <= 0) return MIN_SCALE;
  return MIN_SCALE + (MAX_SCALE - MIN_SCALE) * Math.sqrt(value / max);
}

function lerpX(i: number, count: number): number {
  if (count < 2) return 0;
  return INPUT_X + (i / (count - 1)) * (OUTPUT_X - INPUT_X);
}

// ── CRM funnel ────────────────────────────────────────────────────────────────

export function crmPath(crm: unknown): BluePath {
  if (!isRecord(crm)) return { nodes: [], missing: true };
  const entries = Object.entries(crm)
    .map(([stage, v]) => [stage, num(v)] as const)
    .filter(([, v]) => v !== null) as [string, number][];
  if (entries.length === 0) return { nodes: [], missing: true };

  const max = Math.max(...entries.map(([, v]) => v));
  return {
    missing: false,
    nodes: entries.map(([stage, count], i) => ({
      id: `crm.${stage}`,
      label: `${stage} ${count}`,
      pos: [lerpX(i, entries.length), CRM_LANE_Y, 0],
      value: count,
      scale: scaleFor(count, max),
    })),
  };
}

// ── traffic path ──────────────────────────────────────────────────────────────

/** Referral sessions = every GA4 referrer that isn't GA4's "(direct)" bucket. */
function referralSessions(referrers: unknown): number | null {
  if (!Array.isArray(referrers)) return null;
  let total = 0;
  for (const r of referrers) {
    if (!isRecord(r) || r.source === '(direct)') continue;
    total += num(r.sessions) ?? 0;
  }
  return total;
}

/**
 * The path's last point is the real `revenue` spine stage (pipelineLayout.ts's
 * single-element `outputs` array) when the layout placed one, so the overlay
 * visibly terminates on the pipeline's own end rather than floating in its
 * own lane.
 */
function trafficPositions(outputs: LaidOutNode[]): [number, number, number][] {
  const sink = outputs.find((o) => o.id === 'revenue')?.pos ?? [OUTPUT_X, 0, 0];
  return [
    [INPUT_X, TRAFFIC_LANE_Y, 0],
    [0, TRAFFIC_LANE_Y, 0],
    sink,
  ];
}

/** Sample a point a fraction `t` along the polyline (by segment count, not arc length). */
function alongPath(points: [number, number, number][], t: number): [number, number, number] {
  const segs = points.length - 1;
  if (segs < 1) return points[0] ?? [0, 0, 0];
  const scaled = Math.min(Math.max(t, 0), 1) * segs;
  const i = Math.min(Math.floor(scaled), segs - 1);
  const f = scaled - i;
  const a = points[i];
  const b = points[i + 1];
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}

export function trafficPath(
  traffic: unknown,
  gates: unknown,
  outputs: LaidOutNode[],
): BluePathsData['traffic'] {
  const positions = trafficPositions(outputs);
  const ga4 = isRecord(traffic) ? traffic.ga4 : null;

  const metrics: { id: string; label: string; value: number | null }[] = isRecord(ga4)
    ? [
        { id: 'traffic.sessions', label: 'sessions', value: num(ga4.sessions) },
        { id: 'traffic.pageviews', label: 'pageviews', value: num(ga4.pageviews) },
        { id: 'traffic.referrals', label: 'referrals', value: referralSessions(ga4.referrers) },
      ]
    : [
        { id: 'traffic.sessions', label: 'sessions', value: null },
        { id: 'traffic.pageviews', label: 'pageviews', value: null },
        { id: 'traffic.referrals', label: 'referrals', value: null },
      ];

  const missing = metrics.every((m) => m.value === null);
  const max = Math.max(0, ...metrics.map((m) => m.value ?? 0));

  const nodes: PathNode[] = metrics.map((m, i) => ({
    id: m.id,
    label: m.value == null ? `${m.label} —` : `${m.label} ${m.value}`,
    pos: positions[i],
    value: m.value,
    scale: scaleFor(m.value, max),
  }));

  return { nodes, missing, ...gateMarkers(gates, positions) };
}

/**
 * The three content gates, as ticks at 1/4, 1/2 and 3/4 along the traffic path.
 * A null `gates` (content_gates.json absent) still renders three ticks, labelled
 * "no data" — an unmet gate and an unknown gate must not look identical.
 */
export function gateMarkers(
  gates: unknown,
  positions: [number, number, number][],
): { gates: GateMarker[]; gatesMissing: boolean } {
  const g = isRecord(gates) ? gates : null;
  const referrals = g ? num(g.referral_sessions_30d) : null;
  const streak = g ? num(g.consecutive_daily_days) : null;
  const target = g ? num(g.daily_streak_target) : null;
  const weekly = g ? g.weekly_unlocked : null;

  const specs: { id: string; label: string; met: boolean }[] = [
    {
      id: 'gate.referrals',
      label: referrals == null ? 'referral gate — no data' : `referrals 30d: ${referrals}`,
      met: (referrals ?? 0) > 0,
    },
    {
      id: 'gate.streak',
      label:
        streak == null || target == null
          ? 'daily streak — no data'
          : `daily streak ${streak}/${target}`,
      met: streak != null && target != null && streak >= target,
    },
    {
      id: 'gate.weekly',
      label:
        typeof weekly === 'boolean'
          ? `weekly ${weekly ? 'unlocked' : 'locked'}`
          : 'weekly gate — no data',
      met: weekly === true,
    },
  ];

  return {
    gatesMissing: g === null,
    gates: specs.map((s, i) => ({ ...s, pos: alongPath(positions, (i + 1) / 4) })),
  };
}

export function bluePaths(
  streamnet: { crm: unknown; traffic: unknown; gates: unknown },
  outputs: LaidOutNode[],
): BluePathsData {
  return {
    crm: crmPath(streamnet.crm),
    traffic: trafficPath(streamnet.traffic, streamnet.gates, outputs),
  };
}
