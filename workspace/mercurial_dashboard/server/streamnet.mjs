/**
 * streamnet.mjs — pure data-assembly helper for the "neural net" revenue-stream
 * visualization (hub tab). No HTTP handling; the bridge (Task 5) wires this to
 * a route later. Follows the kanban.mjs/finance.mjs convention: exported pure
 * functions plus one osRoot-parameterized assembly entry point, unit-testable
 * without a running server.
 *
 * Single top-level export:
 *   buildStreamNet(osRoot) -> { inputs, agents, edges, outputs, crm, traffic,
 *                                gates, rules, freshness }
 */

import fsp  from 'node:fs/promises';
import path from 'node:path';
import YAML from 'yaml';
import { countUsage } from './usage.mjs';
import { getFinanceStreams, isFinanceRegenerationFailed } from './finance.mjs';
import { projectManifestAgent } from './manifest.mjs';
import { parseEventLine } from './events.mjs';

const DEFAULT_OS_ROOT = process.env.OS_ROOT ?? '/opt/data/agentic-os-root';

const readJSON = async (p) => JSON.parse(await fsp.readFile(p, 'utf8'));
const readJSONOrNull = async (p) => {
  try { return await readJSON(p); } catch { return null; }
};

// Streams with no recent activity are surfaced as inactive rather than omitted.
// ponytail: literal known-inactive set per the task-3 brief ("today: products"),
// not a computed activity heuristic (finance net is currently 0 for every
// stream in this checkout, so net==0 can't be the signal). Upgrade to a real
// last-activity signal (e.g. per-stream agent/bus recency) if more streams go
// quiet and this list needs to grow on its own.
const KNOWN_INACTIVE = new Set(['products']);

// crm.py's STAGE_ORDER (system/scripts/crm.py) is a stable, rarely-changing
// list — unlike ledger.py's revenue STREAMS taxonomy, which Task 3's ruling
// requires deriving live from /api/finance/streams. Mirrored here verbatim,
// same order, per the brief's guidance on cross-language constants.
const STAGE_ORDER = ['lead', 'cleared', 'compliant', 'specced', 'built', 'deployed', 'earning'];

// ── bus edge scan ───────────────────────────────────────────────────────────

// Filenames present anywhere under system/bus/ that are never message bodies.
const BUS_SKIP_NAMES = new Set(['schema.json', 'reviewer_matrix.yaml']);

/**
 * Walk system/bus/**\/*.json, extract {from,to} pairs from every readable
 * message, and count occurrences. Never throws — a missing/unreadable bus
 * dir or a malformed message file degrades to "no edge", not an error.
 */
export async function scanBusEdges(busDir) {
  let entries = [];
  try {
    entries = await fsp.readdir(busDir, { recursive: true, withFileTypes: true });
  } catch {
    return [];
  }

  const counts = new Map(); // "from||to" -> count
  for (const dirent of entries) {
    if (!dirent.isFile()) continue;
    if (!dirent.name.endsWith('.json') || BUS_SKIP_NAMES.has(dirent.name)) continue;
    const full = path.join(dirent.parentPath ?? dirent.path, dirent.name);
    try {
      const msg = await readJSON(full);
      if (typeof msg.from === 'string' && typeof msg.to === 'string') {
        const key = `${msg.from}||${msg.to}`;
        counts.set(key, (counts.get(key) ?? 0) + 1);
      }
    } catch { /* unreadable/malformed message — skip */ }
  }

  return [...counts.entries()].map(([key, count]) => {
    const [from, to] = key.split('||');
    return { from, to, count };
  });
}

// 60s TTL cache for the bus-directory scan (455+ files spread across many
// per-agent subdirs, so a single mtime check on system/bus/ itself wouldn't
// see writes to nested dirs) — matches the /api/usage caching idiom in
// agentic-bridge.mjs rather than inventing a third pattern.
let _busCache = { at: 0, edges: null };
async function getCachedBusEdges(busDir) {
  const nowMs = Date.now();
  if (!_busCache.edges || nowMs - _busCache.at > 60_000) {
    _busCache = { at: nowMs, edges: await scanBusEdges(busDir) };
  }
  return _busCache.edges;
}

/**
 * Drop any edge referencing an id that isn't a live manifest agent. This is
 * how historical/renamed agent ids (see plan Global Constraints) get
 * excluded — via the join against manifest reality, never a literal denylist.
 */
export function joinEdgesToManifest(rawEdges, validAgentIds) {
  return rawEdges.filter((e) => validAgentIds.has(e.from) && validAgentIds.has(e.to));
}

// ── agents + usage weight ────────────────────────────────────────────────────

// 60s TTL cache, mirrors agentic-bridge.mjs's _usageCache for /api/usage.
let _usageCache = { at: 0, body: null };
async function getCachedUsage(manifestAgents, osRoot) {
  const nowMs = Date.now();
  if (!_usageCache.body || nowMs - _usageCache.at > 60_000) {
    _usageCache = { at: nowMs, body: await countUsage(manifestAgents, nowMs, 30, osRoot) };
  }
  return _usageCache.body;
}

async function buildAgents(manifest, osRoot) {
  const agents = manifest.agents ?? {};
  const usage = await getCachedUsage(agents, osRoot);
  const weightByAgent = new Map(usage.usage.map((u) => [u.agentId, u.count]));
  return Object.entries(agents).map(([id, a]) => ({
    ...projectManifestAgent(id, a),
    tools:  a.tools ?? [],
    weight: weightByAgent.get(id) ?? 0,
  }));
}

// ── inputs / outputs (revenue streams) ───────────────────────────────────────

function buildInputs(financeReport) {
  return Object.keys(financeReport.streams)
    .filter((id) => id !== 'other')
    .map((id) => ({
      id,
      net:    financeReport.streams[id]?.lifetime?.net ?? null,
      active: !KNOWN_INACTIVE.has(id),
    }));
}

function buildOutputs(financeReport, traffic) {
  return Object.keys(financeReport.streams)
    .filter((id) => id !== 'other' && id !== 'platform')
    .map((id) => ({
      id,
      net: financeReport.streams[id]?.lifetime?.net ?? null,
      ...(id === 'chinook_brief' ? { traffic } : {}),
    }));
}

// ── traffic / gates ───────────────────────────────────────────────────────────

async function getTraffic(analyticsDir) {
  return {
    ga4:        await readJSONOrNull(path.join(analyticsDir, 'ga4_latest.json')),
    dailyViews: await readJSONOrNull(path.join(analyticsDir, 'daily_views_latest.json')),
  };
}

async function getGates(analyticsDir) {
  return readJSONOrNull(path.join(analyticsDir, 'content_gates.json'));
}

// ── crm ───────────────────────────────────────────────────────────────────────

/**
 * Count data/crm/pipeline.jsonl (one JSON object per line) by `stage`, in
 * STAGE_ORDER. A missing ledger (no deals recorded yet) degrades to all-zero
 * counts, not a thrown error — same posture as finance/GA4 file handling.
 */
async function getCrmStageCounts(osRoot) {
  const counts = Object.fromEntries(STAGE_ORDER.map((s) => [s, 0]));
  let raw;
  try {
    raw = await fsp.readFile(path.join(osRoot, 'data/crm/pipeline.jsonl'), 'utf8');
  } catch {
    return counts;
  }
  for (const line of raw.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    try {
      const rec = JSON.parse(trimmed);
      if (Object.prototype.hasOwnProperty.call(counts, rec.stage)) counts[rec.stage] += 1;
    } catch { /* malformed line — skip */ }
  }
  return counts;
}

// ── rules (Task 4: enriched rule state + traffic-light) ─────────────────────
//
// Owns the enrichment logic (not agentic-bridge.mjs): rules.yaml/state.json
// parsing already lives here from the Task 3 stub, and this module is already
// the pure, osRoot-parameterized, unit-testable home for streamnet data.
// agentic-bridge.mjs's getRules() (backing /api/rules) imports and wraps
// getEnrichedRules() rather than keeping its own copy of this logic.

// Orchestrator's throttle bookkeeping (system/scripts/orchestrator.py:
// vera_state["throttle"][action.params.get("agent", action.id)]) keys by the
// rule's action.agent when present, else the rule id. Mirrored here rather
// than inventing a second throttle-key convention.
function throttleKey(rule) {
  return rule.action?.agent ?? rule.id;
}

// Trigger staleness check, mirroring orchestrator.py's evaluate_trigger() for
// the two time-based trigger types the dashboard needs a staleness read on.
// ponytail: every other trigger type (file_nonempty, flag_newer_than_state,
// log_failure, dependency_ready, log_stale, audit_critical) is event-driven,
// not time-based, so it's treated as "always due" here — the light then
// reduces to the throttle/error signal, which is the part the dashboard
// actually needs. Not full parity with evaluate_trigger (no time_window
// handling, no log_stale pattern scan) — upgrade those trigger types to their
// own staleness check if the dashboard needs to distinguish them.
async function isRuleDue(rule, osRoot, veraState, nowMs) {
  const t = rule.trigger ?? {};
  if (t.type === 'data_stale') {
    try {
      const st = await fsp.stat(path.join(osRoot, t.path));
      return (nowMs - st.mtimeMs) / 3_600_000 >= (t.max_age_hours ?? 0);
    } catch {
      return false; // nothing to be stale about
    }
  }
  if (t.type === 'state_age') {
    const lastTs = veraState[t.state_key];
    if (lastTs == null) return true;
    return (nowMs / 1000 - lastTs) / 3600 >= (t.max_age_hours ?? 0);
  }
  return true;
}

// Mirrors orchestrator.py's _is_throttled() exactly (same key, same window).
function isThrottled(rule, veraState, nowMs) {
  const lastFailTs = veraState.throttle?.[throttleKey(rule)];
  const throttleMin = rule.throttle_minutes ?? 0;
  if (lastFailTs == null || !throttleMin) return false;
  return (nowMs / 1000 - lastFailTs) < throttleMin * 60;
}

// Most recent events.jsonl line whose `agent` matches the rule's action.agent
// (the file is append-only, so the last match in file order is most recent).
// skipped: the brief's secondary "recent alert-kind log_line" red signal —
// that's a vera.log tail scan with no fixture in this repo state to test
// against; add it if a rule needs a red signal with no action.agent to match.
function lastMatchingEvent(eventLines, agent) {
  if (!agent) return null;
  let last = null;
  for (const line of eventLines) {
    const event = parseEventLine(line);
    if (event && event.agent === agent) last = event;
  }
  return last;
}

function computeLight(rule, { eventLines, due, throttled }) {
  const lastEvent = lastMatchingEvent(eventLines, rule.action?.agent);
  if (lastEvent?.outcome === 'error') return 'red';
  if (due && throttled) return 'amber';
  return 'green';
}

/**
 * Enriched /api/rules shape: the existing { name, sensor, action,
 * throttle_minutes } (unchanged — AutomationCanvas.tsx's rules mode depends
 * on this exact shape) plus { priority, reason, light }.
 */
export async function getEnrichedRules(osRoot) {
  const nowMs = Date.now();
  let doc;
  try {
    doc = YAML.parse(await fsp.readFile(path.join(osRoot, 'system/vera/rules.yaml'), 'utf8'));
  } catch {
    return [];
  }
  const list = Array.isArray(doc) ? doc : doc.rules ?? [];
  const veraState = (await readJSONOrNull(path.join(osRoot, 'system/vera/state.json'))) ?? {};
  let eventLines = [];
  try {
    eventLines = (await fsp.readFile(path.join(osRoot, 'system/logs/events.jsonl'), 'utf8')).split('\n');
  } catch { /* no events yet */ }

  return Promise.all(list.map(async (r) => ({
    name:             r.id ?? r.name ?? 'unnamed',
    sensor:           r.trigger?.type ?? 'unknown',
    action:           r.action?.type ?? 'unknown',
    throttle_minutes: r.throttle_minutes,
    priority:         r.priority,
    reason:           r.reason,
    light: computeLight(r, {
      eventLines,
      due:       await isRuleDue(r, osRoot, veraState, nowMs),
      throttled: isThrottled(r, veraState, nowMs),
    }),
  })));
}

// ── freshness ─────────────────────────────────────────────────────────────────

async function statAge(p, nowMs) {
  try {
    const st = await fsp.stat(p);
    return { generatedAt: st.mtime.toISOString(), ageSeconds: (nowMs - st.mtimeMs) / 1000 };
  } catch {
    return { generatedAt: null, ageSeconds: null };
  }
}

async function buildFreshness(osRoot, financeReport, financeStale, nowMs) {
  const [manifestAge, busAge, crmAge, ga4Age] = await Promise.all([
    statAge(path.join(osRoot, 'system/manifest.json'), nowMs),
    statAge(path.join(osRoot, 'system/bus'), nowMs),
    statAge(path.join(osRoot, 'data/crm/pipeline.jsonl'), nowMs),
    statAge(path.join(osRoot, 'workspace/research_synthesis/marketing/analytics'), nowMs),
  ]);

  const financeGeneratedAt = financeReport.generated ?? null;
  const financeAge = {
    generatedAt: financeGeneratedAt,
    ageSeconds:  financeGeneratedAt ? (nowMs - Date.parse(financeGeneratedAt)) / 1000 : null,
  };

  return [
    { source: 'manifest', ...manifestAge },
    { source: 'bus', ...busAge },
    { source: 'finance', ...financeAge, ...(financeStale ? { stale: true } : {}) },
    { source: 'crm', ...crmAge },
    { source: 'ga4', ...ga4Age },
  ];
}

// ── buildStreamNet ────────────────────────────────────────────────────────────

export async function buildStreamNet(osRoot = DEFAULT_OS_ROOT) {
  const manifestPath     = path.join(osRoot, 'system/manifest.json');
  const busDir           = path.join(osRoot, 'system/bus');
  const analyticsDir     = path.join(osRoot, 'workspace/research_synthesis/marketing/analytics');
  const streamsJsonPath  = path.join(osRoot, 'data/finance/streams_pnl.json');
  const ledgerScriptPath = path.join(osRoot, 'workspace/platform_accounting/scripts/ledger.py');

  const manifest = (await readJSONOrNull(manifestPath)) ?? { agents: {} };
  const financeReport = await getFinanceStreams(streamsJsonPath, ledgerScriptPath);
  const financeStale  = isFinanceRegenerationFailed();

  const validAgentIds = new Set(Object.keys(manifest.agents ?? {}));
  const rawEdges = await getCachedBusEdges(busDir);

  const [agents, traffic, crm, gates, rules] = await Promise.all([
    buildAgents(manifest, osRoot),
    getTraffic(analyticsDir),
    getCrmStageCounts(osRoot),
    getGates(analyticsDir),
    getEnrichedRules(osRoot),
  ]);

  return {
    inputs:  buildInputs(financeReport),
    agents,
    edges:   joinEdgesToManifest(rawEdges, validAgentIds),
    outputs: buildOutputs(financeReport, traffic),
    crm,
    traffic,
    gates,
    rules,
    freshness: await buildFreshness(osRoot, financeReport, financeStale, Date.now()),
  };
}
