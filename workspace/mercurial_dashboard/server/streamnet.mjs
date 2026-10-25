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
import { getFinanceStreams, isFinanceRegenerationFailed, getLatestGa4 } from './finance.mjs';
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

// ── structural edges (org tree) ──────────────────────────────────────────────

/**
 * One edge per agent whose reportsTo resolves to another agent in the same
 * list — the org-tree analog of joinEdgesToManifest above. Always populated
 * (unlike bus edges, which depend on message traffic existing at all), so
 * this is the "skeleton" layer the frontend renders dim and constant.
 * Drops edges to a reportsTo id that isn't a real agent (e.g. 'board') and
 * to a null/absent reportsTo — same join-against-reality principle, not a
 * denylist.
 */
export function buildStructuralEdges(rawAgents) {
  const validIds = new Set(rawAgents.map((a) => a.id));
  return rawAgents
    .filter((a) => a.reportsTo && validIds.has(a.reportsTo))
    .map((a) => ({ from: a.id, to: a.reportsTo, kind: 'structural' }));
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
    // finance.mjs::getLatestGa4 globs ga4_<date>.json and takes the newest —
    // payhip_ga4.py never writes a ga4_latest.json, only ga4_latest.md, so a
    // literal-filename read here was silently always null. One implementation,
    // shared with /api/finance/product-analytics.
    ga4:        await getLatestGa4(analyticsDir),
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
function lastMatchingEvent(eventLines, agent) {
  if (!agent) return null;
  let last = null;
  for (const line of eventLines) {
    const event = parseEventLine(line);
    if (event && event.agent === agent) last = event;
  }
  return last;
}

// ── vera.log alert-kind red signal (the brief's OR-branch) ─────────────────
//
// Rules whose action has no `agent` field (e.g. brief_flag/telegram_alert
// actions, which carry a `message` instead) never appear in events.jsonl by
// agent, so lastMatchingEvent() above can never turn them red. vera.log lines
// for a fired rule look like (confirmed against the real log):
//   [2026-08-27 09:30:09] [INFO] [vera] [ren_daemon_health] telegram_alert — Network coordinator daemon health check
// i.e. `[ts] [LEVEL] [vera] [rule_id] action_type — reason`, so the bracketed
// rule_id is a direct, robust match against rule.id — no message-text
// heuristics needed for the common case.
//
// Same kind classification as agentic-bridge.mjs's emitNewLogLines() (that
// module tails vera.log continuously over SSE; this one is called on-demand,
// so it does a bounded one-shot tail read of the same file instead of
// subscribing to the live stream).
const VERA_LOG_TAIL_BYTES = 256 * 1024; // bounded read; vera.log grows unboundedly and only recent lines matter
const ALERT_RECENCY_MS = 60 * 60 * 1000; // 1h: no shorter-window precedent for a backend "recent" check (the
                                          // frontend's ACTIVE_WINDOW_MS is 5min for live-SSE liveness, too tight
                                          // for an on-demand poll of a log that some rules only touch hourly)
const VERA_LOG_LINE_RE = /^\[[^\]]+\]\s+\[[A-Z]+\]\s+\[vera\]\s+(?:\[(?<ruleId>[^\]]+)\]\s+)?(?<rest>.*)$/;

function classifyLogLineKind(text) {
  return (
    /trigger/i.test(text) ? 'trigger' :
    /error|alert|fail/i.test(text) ? 'alert' :
    /pass/i.test(text) ? 'pass' : 'job'
  );
}

async function readRecentAlertLogLines(osRoot, nowMs) {
  const logPath = path.join(osRoot, 'system/logs/vera.log');
  let raw;
  try {
    const { size } = await fsp.stat(logPath);
    const start = Math.max(0, size - VERA_LOG_TAIL_BYTES);
    const fh = await fsp.open(logPath, 'r');
    const buf = Buffer.alloc(size - start);
    await fh.read(buf, 0, buf.length, start);
    await fh.close();
    raw = buf.toString('utf8');
  } catch {
    return []; // no log yet
  }
  const alerts = [];
  for (const rawLine of raw.split('\n')) {
    const text = rawLine.trim();
    if (!text || classifyLogLineKind(text) !== 'alert') continue;
    const tsMatch = /^\[([^\]]+)\]/.exec(text);
    const ts = tsMatch ? Date.parse(tsMatch[1].replace(' ', 'T')) : NaN;
    if (Number.isNaN(ts) || nowMs - ts > ALERT_RECENCY_MS) continue;
    const ruleId = VERA_LOG_LINE_RE.exec(text)?.groups?.ruleId ?? null;
    alerts.push({ ruleId, text });
  }
  return alerts;
}

// True if a recent alert-kind log line names this rule — by bracketed rule_id
// (the common, robust case) or, when the rule's action does carry an agent,
// by that agent id appearing in the line (covers action.agent rules too).
function namedByRecentAlert(alerts, rule) {
  const agent = rule.action?.agent;
  return alerts.some((a) => a.ruleId === rule.id || (agent && a.text.includes(agent)));
}

function computeLight(rule, { eventLines, alerts, due, throttled }) {
  const lastEvent = lastMatchingEvent(eventLines, rule.action?.agent);
  // red is checked before due/amber deliberately: an error (or a fresh alert)
  // is alarming regardless of whether the rule happens to be due right now —
  // due only gates amber, not red.
  if (lastEvent?.outcome === 'error' || namedByRecentAlert(alerts, rule)) return 'red';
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
  const alerts = await readRecentAlertLogLines(osRoot, nowMs);

  return Promise.all(list.map(async (r) => ({
    name:             r.id ?? r.name ?? 'unnamed',
    sensor:           r.trigger?.type ?? 'unknown',
    action:           r.action?.type ?? 'unknown',
    throttle_minutes: r.throttle_minutes,
    priority:         r.priority,
    reason:           r.reason,
    light: computeLight(r, {
      eventLines,
      alerts,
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
  const analyticsDir = path.join(osRoot, 'workspace/research_synthesis/marketing/analytics');
  const [manifestAge, busAge, crmAge, ga4Age, dailyViewsAge] = await Promise.all([
    statAge(path.join(osRoot, 'system/manifest.json'), nowMs),
    statAge(path.join(osRoot, 'system/bus'), nowMs),
    statAge(path.join(osRoot, 'data/crm/pipeline.jsonl'), nowMs),
    // ga4_*.json only refreshes on the Sunday 08:30 cron; daily_views_latest.json
    // refreshes every morning from brief_body.py — two different cadences, so
    // each gets its own freshness row rather than one shared "analytics dir"
    // mtime that would call the (correctly) daily-fresh file stale.
    statAge(path.join(analyticsDir, 'ga4_latest.md'), nowMs),
    statAge(path.join(analyticsDir, 'daily_views_latest.json'), nowMs),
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
    { source: 'ga4_weekly', ...ga4Age },
    { source: 'daily_views', ...dailyViewsAge },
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
    edges: [
      ...buildStructuralEdges(agents),
      ...joinEdgesToManifest(rawEdges, validAgentIds).map((e) => ({ ...e, kind: 'bus' })),
    ],
    outputs: buildOutputs(financeReport, traffic),
    crm,
    traffic,
    gates,
    rules,
    freshness: await buildFreshness(osRoot, financeReport, financeStale, Date.now()),
  };
}
