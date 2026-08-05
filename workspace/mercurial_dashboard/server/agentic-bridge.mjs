#!/usr/bin/env node
/**
 * agentic-bridge — read-mostly SSE/JSON bridge between the Agentic OS state
 * files and the Mercurial dashboard.
 *
 * Binds to 127.0.0.1 ONLY. Read-only on all OS files except the staged
 * workflow directory (data/vera/staged_workflows/), the kanban overlay, and
 * TODO.md checkbox flips via /api/todos/state (drag-to-done).
 * WP8 implements the apply + prompt endpoints.
 *
 * Endpoints:
 *   GET  /events                    SSE: vera_state, agent_activity, log_line, system_load, tool_call
 *   GET  /api/health                bridge health + live counters
 *   GET  /api/manifest              agents from system/manifest.json (source of truth)
 *   GET  /api/projects              PROJECT.yaml scan (same contract as sync_workspace.py)
 *   GET  /api/rules                 vera rules.yaml as JSON
 *   GET  /api/graph                 graphify-out/graph.json, projected + gzipped (graph-lab prototype)
 *   GET  /api/runs                  open/recent runs (RunTracker) + recent tool_call events
 *   GET  /api/todos/proposals       pending agent task_proposal bus messages (auth: x-mercurial-token)
 *   POST /api/todos/proposals/decide  approve/reject a proposal (writes TODO.md on approve) (auth: x-mercurial-token)
 *   POST /api/agents/:id/prompt     Hermes-routed inference, SSE-streamed tokens
 *   POST /api/workflows/stage       write staged canvas graph (validates + rotates)
 *   POST /api/workflows/apply       atomic rules+manifest+cron triple-write with rollback
 */

import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { exec, execFile, spawn } from 'node:child_process';
import { promisify } from 'node:util';
import { randomUUID } from 'node:crypto';
import zlib from 'node:zlib';
import YAML from 'yaml';
import {
  buildBoards,
  loadOverlay,
  saveOverlay,
  markTaskDone,
} from './kanban.mjs';
import { listProposals, decideProposal } from './proposals.mjs';
import { patchMilestoneStatus } from './career.mjs';
import { countUsage } from './usage.mjs';
import { parseEventLine, parseBusLogLine, RunTracker, buildChainsFromEvents } from './events.mjs';
import { getFinanceStreams, getProductAnalytics } from './finance.mjs';

const execPromise     = promisify(exec);
const execFilePromise = promisify(execFile);

// ── constants ─────────────────────────────────────────────────────────────────
const OS_ROOT       = process.env.OS_ROOT ?? '/opt/data/agentic-os-root';
const PROJECTS_ROOT = path.join(OS_ROOT, 'workspace');
const VERA_STATE    = path.join(OS_ROOT, 'system/vera/state.json');
const VERA_LOG      = path.join(OS_ROOT, 'system/logs/vera.log');
const MANIFEST      = path.join(OS_ROOT, 'system/manifest.json');
const RULES         = path.join(OS_ROOT, 'system/vera/rules.yaml');
const REN_STATE     = path.join(PROJECTS_ROOT, 'network_coordinator/state.json');
const EVENTS_JSONL = path.join(OS_ROOT, 'system/logs/events.jsonl');
const BUS_LOG      = path.join(OS_ROOT, 'system/logs/bus.log');
const STAGED_DIR    = path.join(OS_ROOT, 'data/vera/staged_workflows');
const DRIFT_CHECKER = path.join(OS_ROOT, 'system/scripts/check_scheduler_consistency.py');
const HERMES_BIN    = '/opt/data/home/.local/bin/hermes';

const EDU_ROOT   = path.join(OS_ROOT, 'workspace/education');
const EDU_SR_DIR = path.join(EDU_ROOT, 'results');
const GRAPH_JSON = path.join(OS_ROOT, 'graphify-out/graph.json');

const LEDGER_SCRIPT   = path.join(PROJECTS_ROOT, 'accounting_and_forecast_new/scripts/ledger.py');
const STREAMS_JSON    = path.join(OS_ROOT, 'data/finance/streams_pnl.json');
const ANALYTICS_DIR   = path.join(PROJECTS_ROOT, 'research_synthesis/marketing/analytics');
const TODO_MD         = path.join(OS_ROOT, 'docs/TODO.md');

// Excluded from PROJECT.yaml scan — mirrors sync_workspace.py's exclusion list.
const SCAN_EXCLUDE = new Set([
  'scripts', 'graphify-out', 'curiosity_physics', 'fractal-reflectarray-explorer',
  'accounting_and_forecast_logs', 'accounting_and_forecast_raw', 'node_modules',
]);

const OVERLAY_PATH = path.join(OS_ROOT, 'workspace/mercurial_dashboard/kanban_state.json');
const BRIDGE_LOG   = path.join(OS_ROOT, 'system/logs/mercurial_bridge.log');
const BOARD_INBOX_PATH     = path.join(OS_ROOT, 'system/bus/board/inbox');
const BOARD_PROCESSED_PATH = path.join(OS_ROOT, 'system/bus/board/processed');

const ROADMAP_YAML    = path.join(PROJECTS_ROOT, 'career/credentials/ROADMAP.yaml');
const COMPLETIONS_LOG = path.join(OS_ROOT, 'data/career/credential_completions.jsonl');
const MILESTONE_FLAG  = path.join(OS_ROOT, 'data/career/milestone_completed.json');

const PORT             = Number(process.env.BRIDGE_PORT) || 8787;
const HERMES_MIN_GAP_MS = 3000;
const MAX_RING_BUFFER  = 100;

// Valid node kinds for graph validation
const SENSOR_KINDS = new Set(['file_stale', 'log_failure', 'flag_newer_than_state']);
const ACTION_KINDS = new Set(['run_script', 'telegram_alert', 'hermes_workflow']);

// ── /api/usage cache ──────────────────────────────────────────────────────────
let _usageCache = { at: 0, body: null };
async function handleUsage(res, manifest, osRoot) {
  const nowMs = Date.now();
  if (!_usageCache.body || nowMs - _usageCache.at > 60_000) {
    _usageCache = { at: nowMs, body: await countUsage(manifest.agents ?? {}, nowMs, 30, osRoot) };
  }
  res.writeHead(200, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(_usageCache.body));
}

// ── auth ───────────────────────────────────────────────────────────────────────
function loadEnvToken() {
  try {
    const raw = fs.readFileSync('/opt/data/.env', 'utf8');
    return raw.match(/^MERCURIAL_TOKEN=(.+)$/m)?.[1]?.trim() ?? null;
  } catch { return null; }
}
const MERCURIAL_TOKEN = loadEnvToken();

function loadEnvKey(name) {
  try {
    const raw = fs.readFileSync('/opt/data/.env', 'utf8');
    return raw.match(new RegExp(`^${name}=(.+)$`, 'm'))?.[1]?.trim() || null;
  } catch { return null; }
}
const N8N_API_KEY = loadEnvKey('N8N_API_KEY');
const N8N_BASE_URL = 'http://127.0.0.1:5678';

// ── runtime state ──────────────────────────────────────────────────────────────
const clients = new Set();       // Set<{ res, lastEventId }>
let watcherCount    = 0;
let lastHermesCallMs = 0;
const logRingBuffer = [];        // [{ id, data }] — last MAX_RING_BUFFER log_line events
let logLineId       = 0;         // monotonic counter shared by log_line + tool_call SSE ids
                                  // (must share one number space: Last-Event-ID on reconnect
                                  // is a single value across both event types, per SSE spec)
let logOffset       = 0;         // byte offset into vera.log

const toolCallRingBuffer = [];   // [{ id, data }] — last MAX_RING_BUFFER tool_call events
let eventsOffset     = 0;        // byte offset into events.jsonl
let busLogOffset     = 0;        // byte offset into bus.log
const runTracker     = new RunTracker();

// ── helpers ────────────────────────────────────────────────────────────────────
const readJSON = async (p) => JSON.parse(await fsp.readFile(p, 'utf8'));
const send = (res, code, body) => {
  res.writeHead(code, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(body));
};

// Broadcast with optional SSE id field
const broadcastWithId = (event, data, id) => {
  const idLine = id !== undefined ? `id: ${id}\n` : '';
  const frame = `${idLine}event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
  for (const c of clients) c.res.write(frame);
};
const broadcast = (event, data) => broadcastWithId(event, data, undefined);

const debounce = (fn, ms) => {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
};

async function getRenQuota() {
  try {
    const st = await readJSON(REN_STATE);
    const q = st._quota;
    if (q && typeof q.daily_count === 'number') return Math.max(0, 1000 - q.daily_count);
  } catch { /* Ren not running */ }
  return null;
}

async function countStagedFiles() {
  try {
    const files = (await fsp.readdir(STAGED_DIR)).filter(
      f => f.startsWith('canvas_') && f.endsWith('.yaml'),
    );
    return files.length;
  } catch { return 0; }
}

// ── vera state → vera_state + agent_activity events ─────────────────────────
async function emitVeraState() {
  try {
    const st = await readJSON(VERA_STATE);
    // last_pass is an epoch float in vera's state.json
    const lastPass = typeof st.last_pass === 'number'
      ? new Date(st.last_pass * 1000).toISOString()
      : st.last_pass ?? null;
    // daily_triggers values are { date: 'YYYY-MM-DD', count } — count today only
    const today = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' });
    const triggersToday = Object.values(st.daily_triggers ?? {}).reduce(
      (n, v) => n + (v && v.date === today ? v.count ?? 0 : 0), 0,
    );
    // State heuristic: acting if a pass ran in the last 2 min, sensing < 12 min
    // (inside the 10-min active cadence), idle otherwise.
    let state = 'idle';
    if (lastPass) {
      const ageMin = (Date.now() - new Date(lastPass).getTime()) / 60000;
      if (ageMin < 2) state = 'acting';
      else if (ageMin < 12) state = 'sensing';
    }
    broadcast('vera_state', { state, last_pass: lastPass, triggers_today: triggersToday });
    broadcast('agent_activity', {
      level: state === 'acting' ? 0.85 : state === 'sensing' ? 0.4 : 0.1,
    });
  } catch { /* state file mid-write — next event will catch up */ }
}

// ── vera log tail → log_line events (task ribbons' ground truth) ────────────
async function emitNewLogLines() {
  try {
    const { size } = await fsp.stat(VERA_LOG);
    if (size < logOffset) logOffset = 0; // rotated
    if (size === logOffset) return;
    const fh = await fsp.open(VERA_LOG, 'r');
    const buf = Buffer.alloc(Math.min(size - logOffset, 64 * 1024));
    await fh.read(buf, 0, buf.length, logOffset);
    await fh.close();
    logOffset += buf.length;
    for (const line of buf.toString('utf8').split('\n')) {
      const text = line.trim();
      if (!text) continue;
      const kind =
        /trigger/i.test(text) ? 'trigger' :
        /error|alert|fail/i.test(text) ? 'alert' :
        /pass/i.test(text) ? 'pass' : 'job';
      // Resolve to an agent node id. Agent ids are dotted (career.jordan,
      // secops.lead); grab the first dotted token that isn't a filename so
      // lines like "skipping sales.prospector" or "Triggering secops.lead via
      // .../gateway.sh" still map to a node (the .sh path is skipped).
      const dotted = text.match(/\b[a-z][a-z_]*\.[a-z][a-z_]*\b/gi) ?? [];
      const agentId =
        dotted.find((t) => !/\.(sh|py|json|log|ya?ml|md|txt)$/i.test(t)) ?? 'vera';
      const id = ++logLineId;
      const data = { ts: new Date().toISOString(), agentId, kind, text: text.slice(0, 200) };
      logRingBuffer.push({ id, data });
      if (logRingBuffer.length > MAX_RING_BUFFER) logRingBuffer.shift();
      broadcastWithId('log_line', data, id);
    }
  } catch { /* log may not exist yet */ }
}

// ── events.jsonl tail → tool_call events (run_start/run_end/fetch/infer/write/exec) ──
async function emitToolCallEvents() {
  try {
    const { size } = await fsp.stat(EVENTS_JSONL);
    if (size < eventsOffset) eventsOffset = 0; // rotated
    if (size === eventsOffset) return;
    const fh = await fsp.open(EVENTS_JSONL, 'r');
    const buf = Buffer.alloc(Math.min(size - eventsOffset, 64 * 1024));
    await fh.read(buf, 0, buf.length, eventsOffset);
    await fh.close();
    eventsOffset += buf.length;
    for (const line of buf.toString('utf8').split('\n')) {
      const event = parseEventLine(line);
      if (!event) continue;
      runTracker.onEvent(event);
      const id = ++logLineId;
      toolCallRingBuffer.push({ id, data: event });
      if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
      broadcastWithId('tool_call', event, id);
    }
  } catch { /* events.jsonl may not exist yet */ }
}

// ── bus.log tail → tool_call 'emit' events (only lines carrying run_id) ─────
async function emitBusLogAsToolCalls() {
  try {
    const { size } = await fsp.stat(BUS_LOG);
    if (size < busLogOffset) busLogOffset = 0; // rotated
    if (size === busLogOffset) return;
    const fh = await fsp.open(BUS_LOG, 'r');
    const buf = Buffer.alloc(Math.min(size - busLogOffset, 64 * 1024));
    await fh.read(buf, 0, buf.length, busLogOffset);
    await fh.close();
    busLogOffset += buf.length;
    for (const line of buf.toString('utf8').split('\n')) {
      const event = parseBusLogLine(line);
      if (!event) continue;
      const id = ++logLineId;
      toolCallRingBuffer.push({ id, data: event });
      if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
      broadcastWithId('tool_call', event, id);
    }
  } catch { /* bus.log may not exist yet */ }
}

// agent id (manifest dotted id, e.g. "career.priya") -> project dir name
// (e.g. "career"). Built fresh per call from manifest.json, matching this
// file's existing pattern of re-reading small JSON state files per event
// (getRenQuota, emitVeraState) rather than caching.
async function getAgentProjectMap() {
  try {
    const m = await readJSON(MANIFEST);
    const map = {};
    for (const [id, a] of Object.entries(m.agents ?? {})) {
      if (a?.project) map[id] = a.project;
    }
    return map;
  } catch {
    return {};
  }
}

// ── data/ + workspace/ writes → synthetic 'write' tool_call events ──────────
// Ceiling (accepted): attribution is a best-effort time-window match via
// RunTracker, not exact — see events.mjs's RunTracker doc comment.
async function emitProductWrite(relPath) {
  const project = relPath.split(path.sep)[1] ?? 'unknown'; // data/<project>/... or workspace/<project>/...
  const agentProjectMap = await getAgentProjectMap();
  const runId = runTracker.activeRunFor(project, Date.now(), agentProjectMap);
  const event = {
    ts: new Date().toISOString(),
    run_id: runId ?? '',
    agent: project,
    op: 'write',
    outcome: 'ok',
    detail: `path=${relPath}`,
  };
  if (!event.run_id) return; // no attributable run — don't fabricate a data point
  const id = ++logLineId;
  toolCallRingBuffer.push({ id, data: event });
  if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
  broadcastWithId('tool_call', event, id);
}

// ── Ren quota + staged count → system_load events ────────────────────────────
async function emitSystemLoad() {
  const quota_remaining = await getRenQuota();
  const staged_count    = await countStagedFiles();
  broadcast('system_load', { quota_remaining, staged_count });
}

// ── REST handlers ─────────────────────────────────────────────────────────────

// graph.json is a graphify build artifact (~3MB, mostly fields the graph-lab
// view never touches). Cache the projected/gzipped result keyed on mtime so
// `graphify update .` is picked up without a bridge restart, without
// re-parsing on every request.
let graphCache = null; // { mtimeMs, payload, gz }

async function getGraph() {
  const stat = await fsp.stat(GRAPH_JSON);
  if (graphCache && graphCache.mtimeMs === stat.mtimeMs) return graphCache;

  const raw = await readJSON(GRAPH_JSON);
  const nodeIds = new Set(raw.nodes.map((n) => n.id));
  const nodes = raw.nodes.map((n) => {
    const out = {
      id: n.id, label: n.label ?? n.id, type: n.type,
      community: n.community ?? 0, source_file: n.source_file,
    };
    if (n.type === 'agent' && n.properties) out.properties = n.properties;
    return out;
  });

  const edges = [];
  for (const e of raw.links ?? []) {
    const s = e.source ?? e.from;
    const t = e.target ?? e.to;
    if (!s || !t || !nodeIds.has(s) || !nodeIds.has(t)) continue;
    edges.push({ s, t, w: e.weight ?? e.confidence_score ?? 1 });
  }

  const payload = {
    nodes, edges,
    builtAtCommit: raw.built_at_commit ?? null,
    generatedAt: stat.mtime.toISOString(),
  };
  const gz = zlib.gzipSync(Buffer.from(JSON.stringify(payload)));
  graphCache = { mtimeMs: stat.mtimeMs, payload, gz };
  return graphCache;
}

async function getHealth() {
  let todoUpdatedAt = null;
  try { todoUpdatedAt = (await fsp.stat(TODO_MD)).mtime.toISOString(); } catch { /* docs/TODO.md not present in this checkout */ }
  return {
    ok:              true,
    clients:         clients.size,
    watchers:        watcherCount,
    quota_remaining: await getRenQuota(),
    staged_count:    await countStagedFiles(),
    todo_updated_at: todoUpdatedAt,
  };
}

// ── n8n (read-only) ──────────────────────────────────────────────────────────
// Bridge never writes to n8n and never passes its responses through raw —
// node parameters can carry credential-shaped data, so every response is
// projected down to the fields the dashboard panel actually renders.
async function n8nFetch(path) {
  if (!N8N_API_KEY) return null; // owner setup / API key not configured yet
  const res = await fetch(`${N8N_BASE_URL}${path}`, {
    headers: { 'X-N8N-API-KEY': N8N_API_KEY },
    signal: AbortSignal.timeout(3000),
  });
  if (!res.ok) throw new Error(`n8n ${path} -> ${res.status}`);
  return res.json();
}

async function getN8nStatus() {
  try {
    const health = await fetch(`${N8N_BASE_URL}/healthz`, { signal: AbortSignal.timeout(2000) });
    if (!health.ok) return { status: 'offline' };
  } catch {
    return { status: 'offline' };
  }
  let tunnelUrl = null;
  try { tunnelUrl = (await fsp.readFile(path.join(OS_ROOT, 'data/n8n/tunnel_url'), 'utf8')).trim(); } catch {}
  if (!N8N_API_KEY) return { status: 'needs_api_key', tunnel_url: tunnelUrl };
  return { status: 'online', tunnel_url: tunnelUrl };
}

async function getN8nWorkflows() {
  try {
    const data = await n8nFetch('/api/v1/workflows?limit=100');
    if (!data) return { status: 'needs_api_key', workflows: [] };
    return {
      status: 'online',
      workflows: (data.data ?? []).map(w => ({
        id:         w.id,
        name:       w.name,
        active:     w.active,
        updatedAt:  w.updatedAt,
        webhookPath: (w.nodes ?? []).find(n => n.type === 'n8n-nodes-base.webhook')?.parameters?.path ?? null,
      })),
    };
  } catch {
    return { status: 'offline', workflows: [] };
  }
}

async function getN8nExecutions() {
  try {
    const data = await n8nFetch('/api/v1/executions?limit=20');
    if (!data) return { status: 'needs_api_key', executions: [] };
    return {
      status: 'online',
      executions: (data.data ?? []).map(e => ({
        id:          e.id,
        workflowId:  e.workflowId,
        status:      e.status,
        mode:        e.mode,
        startedAt:   e.startedAt,
        stoppedAt:   e.stoppedAt,
      })),
    };
  } catch {
    return { status: 'offline', executions: [] };
  }
}

async function getManifest() {
  const m = await readJSON(MANIFEST);
  const agents = Object.entries(m.agents ?? {}).map(([id, a]) => ({
    id,
    name:         a.name ?? id,
    role:         a.role ?? '',
    status:       a.status ?? 'active',
    schedule:     a.automation?.schedule,
    soul:         a.soul,
    boundaries:   a.constraints ?? a.boundaries ?? [],
    project:      a.project,
    hasAutomation: !!a.automation,
  }));
  return { agents };
}

async function getProjects() {
  const entries = await fsp.readdir(PROJECTS_ROOT, { withFileTypes: true });
  const projects = [];
  for (const e of entries) {
    if (!e.isDirectory() || SCAN_EXCLUDE.has(e.name)) continue;
    const yamlPath = path.join(PROJECTS_ROOT, e.name, 'PROJECT.yaml');
    try {
      const doc = YAML.parse(await fsp.readFile(yamlPath, 'utf8'));
      if (!doc || typeof doc !== 'object') continue;
      const agentIds = doc.agents
        ? doc.agents.map((a) => a.agent_id).filter(Boolean)
        : doc.agent_id ? [doc.agent_id] : [];
      let lastActivity;
      try {
        lastActivity = (await fsp.stat(path.join(PROJECTS_ROOT, e.name))).mtime.toISOString();
      } catch { /* leave undefined */ }
      let lastCommit;
      try {
        const { stdout } = await execFilePromise('git', [
          '-C', path.join(PROJECTS_ROOT, e.name),
          'log', '--oneline', '-1', '--format=%s',
        ]);
        lastCommit = stdout.trim() || undefined;
      } catch { /* not a git repo */ }
      projects.push({
        // Directory name is canonical (template: "should match the directory
        // name"); doc.name is unreliable in single-agent files where the
        // project and agent `name:` keys collide and YAML last-wins.
        name:       e.name,
        status:     doc.status ?? (agentIds.length ? 'active' : 'workspace_only'),
        dataDomain: doc.data_domain,
        agentIds,
        lastActivity,
        lastCommit,
      });
    } catch { /* no PROJECT.yaml — not registered, skip (matches sync behavior) */ }
  }
  projects.sort((a, b) => (b.lastActivity ?? '').localeCompare(a.lastActivity ?? ''));
  return { projects };
}

async function getRules() {
  const doc = YAML.parse(await fsp.readFile(RULES, 'utf8'));
  const list = Array.isArray(doc) ? doc : doc.rules ?? [];
  // rules.yaml shape: { rules: [ { id, priority, trigger: {type,...},
  //                                action: {type,...}, throttle_minutes } ] }
  const rules = list.map((r) => ({
    name:             r.id ?? r.name ?? 'unnamed',
    sensor:           r.trigger?.type ?? 'unknown',
    action:           r.action?.type ?? 'unknown',
    throttle_minutes: r.throttle_minutes,
  }));
  return { rules };
}

async function getRuns() {
  const recentEvents = toolCallRingBuffer.map((e) => e.data);
  let rosterAgentIds = [];
  try {
    const m = await readJSON(MANIFEST);
    rosterAgentIds = Object.keys(m.agents ?? {});
  } catch { /* manifest unreadable — chains will be empty, not fabricated */ }
  const agentProjectMap = await getAgentProjectMap();
  const chains = buildChainsFromEvents(recentEvents, rosterAgentIds, agentProjectMap);
  return {
    runs: runTracker.toJSON(),
    recent_events: recentEvents,
    chains: Object.fromEntries(chains),
  };
}

async function getCareerRoadmap() {
  const script = path.join(PROJECTS_ROOT, 'career/scripts/roadmap_status.py');
  const { stdout } = await execFilePromise('python3', [script, '--format', 'json'],
    { timeout: 10_000 });
  return JSON.parse(stdout);
}

// ── education helpers ─────────────────────────────────────────────────────────

/** Return list of { id, course, total_questions } for all banks that have a test_bank.json */
async function getEduBanks() {
  let entries;
  try {
    entries = await fsp.readdir(EDU_ROOT, { withFileTypes: true });
  } catch {
    return [];
  }
  const banks = [];
  for (const e of entries) {
    if (!e.isDirectory()) continue;
    const bankPath = path.join(EDU_ROOT, e.name, 'test_bank.json');
    try {
      const raw = await fsp.readFile(bankPath, 'utf8');
      const doc = JSON.parse(raw);
      const meta = doc.metadata ?? {};
      banks.push({ id: e.name, course: meta.course ?? e.name, total_questions: meta.total_questions ?? 0 });
    } catch { /* no test_bank.json — skip */ }
  }
  return banks;
}

/** Flatten all sections' questions into one array (multiple_choice only), merge SR card data. */
async function getEduDrill(bank) {
  const bankPath  = path.join(EDU_ROOT, bank, 'test_bank.json');
  const srPath    = path.join(EDU_SR_DIR, `${bank}_sr_state.json`);
  const bankDoc   = JSON.parse(await fsp.readFile(bankPath, 'utf8'));
  let srState     = { version: 1, cards: {} };
  try { srState = JSON.parse(await fsp.readFile(srPath, 'utf8')); } catch { /* missing is fine */ }

  const sections = bankDoc.sections ?? {};
  const questions = [];
  for (const [sectionName, sec] of Object.entries(sections)) {
    for (const q of (sec.questions ?? [])) {
      if (q.type !== 'multiple_choice') continue;
      questions.push({ ...q, section: sectionName, sr: srState.cards[q.id] ?? null });
    }
  }
  return { bank, questions };
}

/** Get latest weekly exam manifest for a bank. */
async function getLatestExam(bank) {
  const weeklyDir = path.join(EDU_ROOT, bank, 'exams/weekly');
  let files;
  try {
    files = (await fsp.readdir(weeklyDir)).filter(f => f.endsWith('_manifest.json'));
  } catch {
    return { bank, exam: null };
  }
  if (!files.length) return { bank, exam: null };
  files.sort();
  const newest  = files[files.length - 1];
  const manifest = JSON.parse(await fsp.readFile(path.join(weeklyDir, newest), 'utf8'));
  const pdfName = newest.replace('_manifest.json', '_exam.pdf');
  // Stat-check the PDF exists — not a hard error, just omit if missing
  let pdfExists = false;
  try { await fsp.stat(path.join(weeklyDir, pdfName)); pdfExists = true; } catch {}
  return {
    bank,
    exam:           manifest.exam ?? null,
    date:           manifest.date ?? null,
    pdf:            pdfExists ? pdfName : null,
    path:           `workspace/education/${bank}/exams/weekly/`,
    question_count: (manifest.questions ?? []).length,
  };
}

/** Apply SM-2-lite update and persist SR state. */
async function postEduReview(bank, questionId, quality) {
  const srPath = path.join(EDU_SR_DIR, `${bank}_sr_state.json`);
  let state = { version: 1, cards: {} };
  try { state = JSON.parse(await fsp.readFile(srPath, 'utf8')); } catch {}

  const today = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' });
  let card = state.cards[questionId] ?? { easiness: 2.5, interval: 0, reps: 0 };
  const q = quality;
  card.easiness = Math.max(1.3, card.easiness + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)));
  if (q < 3) {
    card.reps     = 0;
    card.interval = 1;
  } else {
    card.reps    += 1;
    card.interval = card.reps === 1 ? 1 : card.reps === 2 ? 6 : Math.round(card.interval * card.easiness);
  }
  const next = new Date(today);
  next.setDate(next.getDate() + card.interval);
  card.next_review = next.toISOString().slice(0, 10);
  state.cards[questionId] = card;

  // Atomic write: tmp + rename
  await fsp.mkdir(EDU_SR_DIR, { recursive: true });
  const tmp = srPath + '.tmp';
  await fsp.writeFile(tmp, JSON.stringify(state, null, 2));
  await fsp.rename(tmp, srPath);

  return { ok: true, card: { ...card } };
}

// ── stage + apply helpers ─────────────────────────────────────────────────────
async function stageWorkflow(body) {
  // Validate structure
  if (!Array.isArray(body.nodes) || body.nodes.length === 0) {
    const err = new Error('invalid_graph: nodes must be a non-empty array');
    err.status = 422;
    throw err;
  }
  if (!Array.isArray(body.edges)) {
    const err = new Error('invalid_graph: edges must be an array');
    err.status = 422;
    throw err;
  }
  const nodeIds = new Set(body.nodes.map(n => n.id));
  for (const edge of body.edges) {
    if (!nodeIds.has(edge.source)) {
      const err = new Error(`invalid_graph: edge source '${edge.source}' not found in nodes`);
      err.status = 422;
      throw err;
    }
    if (!nodeIds.has(edge.target)) {
      const err = new Error(`invalid_graph: edge target '${edge.target}' not found in nodes`);
      err.status = 422;
      throw err;
    }
  }

  await fsp.mkdir(STAGED_DIR, { recursive: true });
  const file = path.join(
    STAGED_DIR,
    `canvas_${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.yaml`,
  );
  await fsp.writeFile(file, YAML.stringify({
    staged_at: new Date().toISOString(),
    source:    'mercurial_dashboard',
    note:      'Staged only — apply via /api/workflows/apply (writes rules.yaml + manifest + cron together).',
    graph:     body,
  }));

  // Rotate: keep newest 20
  try {
    const allFiles = (await fsp.readdir(STAGED_DIR))
      .filter(f => f.startsWith('canvas_') && f.endsWith('.yaml'))
      .sort();
    for (const f of allFiles.slice(0, Math.max(0, allFiles.length - 20))) {
      await fsp.unlink(path.join(STAGED_DIR, f)).catch(() => {});
    }
  } catch { /* ignore */ }

  return { status: 'staged', file };
}

async function getNewestStagedFile() {
  let entries;
  try {
    entries = await fsp.readdir(STAGED_DIR);
  } catch {
    const err = new Error('no staged files');
    err.status = 409;
    throw err;
  }
  const files = entries.filter(f => f.startsWith('canvas_') && f.endsWith('.yaml'));
  if (!files.length) {
    const err = new Error('no staged files');
    err.status = 409;
    throw err;
  }
  files.sort();
  return path.join(STAGED_DIR, files[files.length - 1]);
}

async function composeSystemPrompt(agentEntry) {
  let soul   = '';
  let memory = '';
  if (agentEntry.soul) {
    try { soul = await fsp.readFile(agentEntry.soul, 'utf8'); } catch {}
  }
  if (agentEntry.memory) {
    try {
      const full = await fsp.readFile(agentEntry.memory, 'utf8');
      memory = full.slice(0, 2048); // first 2KB only
    } catch {}
  }
  return [soul, memory].filter(Boolean).join('\n\n---\n\n');
}

async function rollback(backupRules, backupCrontab) {
  try {
    const tmpRules = RULES + '.rollback.tmp';
    await fsp.writeFile(tmpRules, backupRules);
    await fsp.rename(tmpRules, RULES);
  } catch {}
  try {
    const tmpCron = '/tmp/mercurial_bridge_cron_backup.txt';
    await fsp.writeFile(tmpCron, backupCrontab);
    await execPromise(`crontab ${tmpCron}`);
    await fsp.unlink(tmpCron).catch(() => {});
  } catch {}
}

async function applyWorkflow() {
  // Read and parse newest staged file
  const stagedPath    = await getNewestStagedFile();
  const stagedContent = YAML.parse(await fsp.readFile(stagedPath, 'utf8'));
  const graph         = stagedContent.graph ?? stagedContent;
  const nodes         = graph.nodes ?? [];
  const edges         = graph.edges ?? [];

  // Build node lookup
  const nodeById = new Map(nodes.map(n => [n.id, n]));

  // Collect valid rules — direct sensor→action edges
  const directEdges = [];
  for (const edge of edges) {
    const src = nodeById.get(edge.source);
    const tgt = nodeById.get(edge.target);
    if (!src || !tgt) continue;
    if (SENSOR_KINDS.has(src.data?.kind) && ACTION_KINDS.has(tgt.data?.kind)) {
      directEdges.push({ edge, src, tgt, throttle_minutes: edge.data?.throttle_minutes ?? undefined, priority: edge.data?.priority ?? 5 });
    }
  }

  // Also detect 2-hop sensor→throttle_modifier→action paths
  const adjMap = new Map();
  for (const edge of edges) {
    if (!adjMap.has(edge.source)) adjMap.set(edge.source, []);
    adjMap.get(edge.source).push(edge.target);
  }
  const pathEdges = [];
  for (const sn of nodes.filter(n => SENSOR_KINDS.has(n.data?.kind))) {
    for (const mid1 of (adjMap.get(sn.id) ?? [])) {
      const midNode = nodeById.get(mid1);
      if (!midNode || midNode.data?.kind !== 'throttle') continue;
      for (const mid2 of (adjMap.get(mid1) ?? [])) {
        const an = nodeById.get(mid2);
        if (!an || !ACTION_KINDS.has(an.data?.kind)) continue;
        // Only add if not already captured as a direct edge
        if (!directEdges.some(de => de.src.id === sn.id && de.tgt.id === an.id)) {
          pathEdges.push({
            src:              sn,
            tgt:              an,
            throttle_minutes: midNode.data?.throttle_minutes ?? undefined,
            priority:         midNode.data?.priority ?? 5,
          });
        }
      }
    }
  }

  if (directEdges.length === 0 && pathEdges.length === 0) {
    const err = new Error('invalid graph: no valid sensor→action edges');
    err.status = 422;
    err.detail = `Each edge must connect a sensor node (${[...SENSOR_KINDS].join(', ')}) to an action node (${[...ACTION_KINDS].join(', ')})`;
    throw err;
  }

  // Convert to rules.yaml entries
  const newRules = [
    ...directEdges.map(({ edge, src, tgt, throttle_minutes, priority }) => ({
      id:               edge.id ?? `${src.data.label ?? src.data.kind}_to_${tgt.data.label ?? tgt.data.kind}`,
      priority,
      trigger:          { type: src.data.label ?? src.data.kind },
      action:           { type: tgt.data.label ?? tgt.data.kind },
      ...(throttle_minutes ? { throttle_minutes } : {}),
    })),
    ...pathEdges.map(({ src, tgt, throttle_minutes, priority }) => ({
      id:               `${src.data.label ?? src.data.kind}_to_${tgt.data.label ?? tgt.data.kind}`,
      priority,
      trigger:          { type: src.data.label ?? src.data.kind },
      action:           { type: tgt.data.label ?? tgt.data.kind },
      ...(throttle_minutes ? { throttle_minutes } : {}),
    })),
  ];

  // ── Step 1: Take backups ────────────────────────────────────────────────────
  const backupRules = await fsp.readFile(RULES, 'utf8');
  let backupCrontab = '';
  try {
    const { stdout } = await execPromise('crontab -l');
    backupCrontab = stdout;
  } catch { /* no crontab installed */ }

  // ── Step 2: Write new rules.yaml to temp file ───────────────────────────────
  const tmpRules = RULES + '.tmp';
  await fsp.writeFile(tmpRules, YAML.stringify({ rules: newRules }));

  // ── Step 3: Atomic install ──────────────────────────────────────────────────
  try {
    // 3a. Atomic rename (same filesystem — instantaneous)
    await fsp.rename(tmpRules, RULES);

    // 3b. manifest.scheduler.jobs unchanged — sensor→action rules don't create
    //     new cron jobs, so no manifest write needed.

    // 3c. Crontab — remove any prior bridge-managed lines (tagged with
    //     '# MERCURIAL_BRIDGE'); add nothing new for rules-only workflows.
    const cronLines = backupCrontab.split('\n');
    const filtered  = cronLines.filter(l => !l.includes('# MERCURIAL_BRIDGE')).join('\n');
    if (filtered !== backupCrontab) {
      const tmpCron = '/tmp/mercurial_bridge_cron_new.txt';
      await fsp.writeFile(tmpCron, filtered);
      await execPromise(`crontab ${tmpCron}`);
      await fsp.unlink(tmpCron).catch(() => {});
    }
  } catch (installErr) {
    // Ensure temp file is cleaned up before rollback
    await fsp.unlink(tmpRules).catch(() => {});
    await rollback(backupRules, backupCrontab);
    throw installErr;
  }

  // ── Step 4: Drift checker — final arbiter ───────────────────────────────────
  let driftOk     = true;
  let driftOutput = '';
  try {
    const result = await execFilePromise('python3', [DRIFT_CHECKER]);
    driftOutput  = (result.stdout ?? '') + (result.stderr ?? '');
  } catch (driftErr) {
    driftOk     = false;
    driftOutput = (driftErr.stdout ?? '') + (driftErr.stderr ?? '') || String(driftErr);
  }

  if (!driftOk) {
    await rollback(backupRules, backupCrontab);
    const err   = new Error('drift_check_failed');
    err.status  = 409;
    err.detail  = driftOutput.slice(-1000);
    throw err;
  }

  // ── Step 5: Rotate staged_workflows — keep newest 20 ───────────────────────
  try {
    const allFiles = (await fsp.readdir(STAGED_DIR))
      .filter(f => f.startsWith('canvas_') && f.endsWith('.yaml'))
      .sort();
    for (const f of allFiles.slice(0, Math.max(0, allFiles.length - 20))) {
      await fsp.unlink(path.join(STAGED_DIR, f)).catch(() => {});
    }
  } catch { /* staged dir may not exist */ }

  return { applied: true, rule_count: newRules.length };
}

// ── server ────────────────────────────────────────────────────────────────────
const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  try {
    // ── SSE endpoint (no auth — read-only event stream) ──────────────────────
    if (req.method === 'GET' && url.pathname === '/events') {
      res.writeHead(200, {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        Connection:      'keep-alive',
      });
      res.write(': connected\n\n');
      // Replay missed log_line events for reconnecting clients
      const lastEventId = parseInt(req.headers['last-event-id'] ?? '0', 10) || 0;
      if (lastEventId > 0) {
        for (const entry of logRingBuffer) {
          if (entry.id > lastEventId) {
            res.write(`id: ${entry.id}\nevent: log_line\ndata: ${JSON.stringify(entry.data)}\n\n`);
          }
        }
        for (const entry of toolCallRingBuffer) {
          if (entry.id > lastEventId) {
            res.write(`id: ${entry.id}\nevent: tool_call\ndata: ${JSON.stringify(entry.data)}\n\n`);
          }
        }
      }
      const clientState = { res, lastEventId };
      clients.add(clientState);
      req.on('close', () => clients.delete(clientState));
      emitVeraState();
      emitSystemLoad();
      return;
    }

    // ── GET endpoints (no auth) ───────────────────────────────────────────────
    if (req.method === 'GET' && url.pathname === '/api/health')   return send(res, 200, await getHealth());
    if (req.method === 'GET' && url.pathname === '/api/manifest') return send(res, 200, await getManifest());
    if (req.method === 'GET' && url.pathname === '/api/projects') return send(res, 200, await getProjects());
    if (req.method === 'GET' && url.pathname === '/api/rules')    return send(res, 200, await getRules());
    if (req.method === 'GET' && url.pathname === '/api/runs')     return send(res, 200, await getRuns());
    if (req.method === 'GET' && url.pathname === '/api/n8n/status')     return send(res, 200, await getN8nStatus());
    if (req.method === 'GET' && url.pathname === '/api/n8n/workflows')  return send(res, 200, await getN8nWorkflows());
    if (req.method === 'GET' && url.pathname === '/api/n8n/executions') return send(res, 200, await getN8nExecutions());
    if (req.method === 'GET' && url.pathname === '/api/finance/streams') {
      return send(res, 200, await getFinanceStreams(STREAMS_JSON, LEDGER_SCRIPT));
    }
    if (req.method === 'GET' && url.pathname === '/api/finance/product-analytics') {
      return send(res, 200, await getProductAnalytics(ANALYTICS_DIR));
    }
    if (req.method === 'GET' && url.pathname === '/api/usage') {
      const manifest = await readJSON(MANIFEST);
      return handleUsage(res, manifest, OS_ROOT);
    }
    if (req.method === 'GET' && url.pathname === '/api/graph') {
      try {
        const { payload, gz } = await getGraph();
        if ((req.headers['accept-encoding'] ?? '').includes('gzip')) {
          res.writeHead(200, { 'Content-Type': 'application/json', 'Content-Encoding': 'gzip' });
          return res.end(gz);
        }
        return send(res, 200, payload);
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }
    if (req.method === 'GET' && url.pathname === '/api/career/roadmap') {
      try {
        return send(res, 200, await getCareerRoadmap());
      } catch {
        return send(res, 500, { error: 'roadmap unavailable' });
      }
    }

    if (req.method === 'PATCH' && url.pathname.startsWith('/api/career/roadmap/')) {
      const id = url.pathname.slice('/api/career/roadmap/'.length);
      if (!id) return send(res, 400, { error: 'missing milestone id' });

      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 4_096) return send(res, 413, { error: 'payload too large' });
      }
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

      const { status } = body ?? {};
      if (typeof status !== 'string') return send(res, 400, { error: 'status must be a string' });

      try {
        await patchMilestoneStatus(ROADMAP_YAML, COMPLETIONS_LOG, MILESTONE_FLAG, id, status);
        return send(res, 200, { ok: true });
      } catch (err) {
        return send(res, err.status ?? 500, { error: err.message });
      }
    }

    if (req.method === 'GET' && url.pathname === '/api/todos') {
      try {
        const boards = await buildBoards(OS_ROOT, OVERLAY_PATH);
        return send(res, 200, { boards });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    if (req.method === 'GET' && url.pathname === '/api/education/banks') {
      try {
        const banks = await getEduBanks();
        return send(res, 200, { banks });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    if (req.method === 'GET' && url.pathname === '/api/education/drill') {
      try {
        const bank = url.searchParams.get('bank');
        const banks = await getEduBanks();
        if (!bank || !banks.find(b => b.id === bank)) {
          return send(res, 400, { error: 'invalid or missing bank parameter' });
        }
        return send(res, 200, await getEduDrill(bank));
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    if (req.method === 'GET' && url.pathname === '/api/education/latest-exam') {
      try {
        const bank = url.searchParams.get('bank');
        const banks = await getEduBanks();
        if (!bank || !banks.find(b => b.id === bank)) {
          return send(res, 400, { error: 'invalid or missing bank parameter' });
        }
        return send(res, 200, await getLatestExam(bank));
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // /api/todos/state — no auth (bridge is loopback-only; writes dashboard
    // overlay, plus the source TODO.md checkbox for done moves)
    if (req.method === 'POST' && url.pathname === '/api/todos/state') {
      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 65_536) return send(res, 413, { error: 'payload too large' });
      }
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

      const { key, column, boardId } = body ?? {};
      if (typeof key !== 'string' || !/^[0-9a-f]{40}$/.test(key)) {
        return send(res, 400, { error: 'key must be a 40-char hex string' });
      }
      if (column !== 'backlog' && column !== 'in_progress' && column !== 'done') {
        return send(res, 400, { error: 'column must be backlog, in_progress or done' });
      }

      // done → write [x] back into the source TODO.md (source truth), drop any
      // overlay entry, and log the transition for downstream readers.
      if (column === 'done') {
        if (typeof boardId !== 'string' || !/^[\w-]+$/.test(boardId)) {
          return send(res, 400, { error: 'boardId required for done moves' });
        }
        try {
          const text    = await markTaskDone(OS_ROOT, boardId, key);
          const overlay = await loadOverlay(OVERLAY_PATH);
          delete overlay.overlay[key];
          await saveOverlay(OVERLAY_PATH, overlay);
          await fsp.appendFile(
            BRIDGE_LOG,
            `${new Date().toISOString()} [mercurial_bridge] kanban_done board=${boardId} key=${key} text="${text}"\n`,
          );
          return send(res, 200, { ok: true });
        } catch (err) {
          return send(res, err.status ?? 500, { error: err.message ?? String(err) });
        }
      }

      try {
        const overlay = await loadOverlay(OVERLAY_PATH);
        overlay.overlay[key] = { column, movedAt: new Date().toISOString() };
        await saveOverlay(OVERLAY_PATH, overlay);
        return send(res, 200, { ok: true });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // /api/todos/proposals — agent-proposed backlog tasks awaiting review.
    // Requires x-mercurial-token (unlike /api/todos/state, which stays
    // no-auth by deliberate choice — out of scope for this fix, do not
    // "fix" that inconsistency without a separate explicit decision).
    if (req.method === 'GET' && url.pathname === '/api/todos/proposals') {
      if (!MERCURIAL_TOKEN || req.headers['x-mercurial-token'] !== MERCURIAL_TOKEN) {
        return send(res, 401, { error: 'unauthorized' });
      }
      try {
        const proposals = await listProposals(BOARD_INBOX_PATH);
        return send(res, 200, { proposals });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // /api/todos/proposals/decide — approve writes into the project's
    // TODO.md agent-intake block; reject just archives the bus message.
    // Requires x-mercurial-token (unlike /api/todos/state, which stays
    // no-auth by deliberate choice — out of scope for this fix, do not
    // "fix" that inconsistency without a separate explicit decision).
    if (req.method === 'POST' && url.pathname === '/api/todos/proposals/decide') {
      if (!MERCURIAL_TOKEN || req.headers['x-mercurial-token'] !== MERCURIAL_TOKEN) {
        return send(res, 401, { error: 'unauthorized' });
      }
      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 65_536) return send(res, 413, { error: 'payload too large' });
      }
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

      const { id, verdict } = body ?? {};
      if (typeof id !== 'string' || !id) {
        return send(res, 400, { error: 'id must be a non-empty string' });
      }
      if (verdict !== 'approve' && verdict !== 'reject') {
        return send(res, 400, { error: 'verdict must be approve or reject' });
      }

      try {
        const result = await decideProposal(OS_ROOT, BOARD_INBOX_PATH, BOARD_PROCESSED_PATH, id, verdict);
        await fsp.appendFile(
          BRIDGE_LOG,
          `${new Date().toISOString()} [mercurial_bridge] kanban_proposal id=${id} project=${result.project} verdict=${verdict} written=${result.written} from=${result.from}\n`,
        );
        return send(res, 200, { ok: true, written: result.written });
      } catch (err) {
        return send(res, err.status ?? 500, { error: err.message ?? String(err) });
      }
    }

    // ── POST endpoints (all require auth) ────────────────────────────────────
    if (req.method === 'POST') {
      if (!MERCURIAL_TOKEN || req.headers['x-mercurial-token'] !== MERCURIAL_TOKEN) {
        return send(res, 401, { error: 'unauthorized' });
      }

      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 1_048_576) return send(res, 413, { error: 'payload too large' });
      }
      const body = raw ? JSON.parse(raw) : {};

      // /api/workflows/stage
      if (url.pathname === '/api/workflows/stage') {
        try {
          return send(res, 200, await stageWorkflow(body));
        } catch (err) {
          return send(res, err.status ?? 500, { error: err.message });
        }
      }

      // /api/workflows/apply
      if (url.pathname === '/api/workflows/apply') {
        try {
          return send(res, 200, await applyWorkflow());
        } catch (err) {
          return send(res, err.status ?? 500, { error: err.message, detail: err.detail });
        }
      }

      // /api/education/review
      if (url.pathname === '/api/education/review') {
        const { bank, question_id, quality } = body ?? {};
        if (typeof bank !== 'string') return send(res, 400, { error: 'bank is required' });
        if (typeof quality !== 'number' || quality < 0 || quality > 5) {
          return send(res, 400, { error: 'quality must be a number 0–5' });
        }
        const banks = await getEduBanks();
        if (!banks.find(b => b.id === bank)) return send(res, 400, { error: 'invalid bank' });
        // Validate question_id exists in test_bank
        try {
          const bankDoc = JSON.parse(await fsp.readFile(path.join(EDU_ROOT, bank, 'test_bank.json'), 'utf8'));
          const allIds = Object.values(bankDoc.sections ?? {}).flatMap(s => (s.questions ?? []).map(q => q.id));
          if (!allIds.includes(question_id)) return send(res, 400, { error: 'question_id not found in bank' });
        } catch {
          return send(res, 500, { error: 'could not read test bank' });
        }
        try {
          return send(res, 200, await postEduReview(bank, question_id, quality));
        } catch (err) {
          return send(res, 500, { error: String(err) });
        }
      }

      // /api/agents/:id/prompt
      const agentMatch = url.pathname.match(/^\/api\/agents\/([^/]+)\/prompt$/);
      if (agentMatch) {
        const agentId = decodeURIComponent(agentMatch[1]);

        // Rate limiting
        const now = Date.now();
        const gap = now - lastHermesCallMs;
        if (lastHermesCallMs > 0 && gap < HERMES_MIN_GAP_MS) {
          return send(res, 429, { error: 'rate_limited', retry_after_ms: HERMES_MIN_GAP_MS - gap });
        }
        const quota = await getRenQuota();
        if (quota !== null && quota <= 0) {
          return send(res, 429, { error: 'quota_exhausted' });
        }

        // Load agent entry from manifest
        const manifest    = await readJSON(MANIFEST);
        const agentEntry  = manifest.agents?.[agentId];
        if (!agentEntry) {
          return send(res, 404, { error: `agent '${agentId}' not found in manifest` });
        }

        // Validate prompt
        if (typeof body.prompt !== 'string' || !body.prompt.trim()) {
          return send(res, 400, { error: 'prompt is required' });
        }

        const requestId = body.request_id ?? randomUUID();

        // Compose system prompt from SOUL + MEMORY
        const composed  = await composeSystemPrompt(agentEntry);
        const fullQuery = composed
          ? `${composed}\n\n---\n\nUser: ${body.prompt}`
          : body.prompt;
        const model = agentEntry.model ?? 'google/gemini-2.0-flash-exp:free';

        const child = spawn(HERMES_BIN, [
          'chat', '-Q', '-q', fullQuery, '-m', model,
        ], { env: { ...process.env, HOME: '/opt/data/home' } });

        lastHermesCallMs = Date.now();

        let responded = false;
        let stderr    = '';

        // 90-second hard timeout — kills child and signals done to SSE clients
        const HERMES_TIMEOUT_MS = 90_000;
        const hermesTimer = setTimeout(() => {
          if (responded) return;
          responded = true;
          child.kill();
          broadcast('prompt_token', { request_id: requestId, token: '', done: true, error: 'timeout' });
          send(res, 504, { error: 'hermes timeout' });
        }, HERMES_TIMEOUT_MS);

        child.stdout.on('data', (chunk) => {
          broadcast('prompt_token', { request_id: requestId, token: chunk.toString('utf8'), done: false });
        });

        child.stderr.on('data', (d) => { stderr += d.toString(); });

        child.on('close', (code) => {
          clearTimeout(hermesTimer);
          if (responded) return;
          responded = true;
          if (code === 0) {
            broadcast('prompt_token', { request_id: requestId, token: '', done: true });
            send(res, 200, { queued: true, request_id: requestId });
          } else {
            broadcast('prompt_token', { request_id: requestId, token: '', done: true, error: `hermes exit ${code}` });
            send(res, 500, { error: `hermes exited with code ${code}`, stderr: stderr.slice(-500) });
          }
        });

        child.on('error', (err) => {
          clearTimeout(hermesTimer);
          if (responded) return;
          responded = true;
          broadcast('prompt_token', { request_id: requestId, token: '', done: true, error: err.message });
          send(res, 500, { error: err.message });
        });

        return; // Response handled in close/error callbacks
      }
    }

    send(res, 404, { error: 'not found' });
  } catch (err) {
    send(res, 500, { error: String(err) });
  }
});

// ── watchers ──────────────────────────────────────────────────────────────────
function addWatcher(dirPath, fn, options = {}) {
  try {
    const w = fs.watch(dirPath, options, fn);
    watcherCount++;
    w.on('close', () => { watcherCount--; });
  } catch { /* dir missing — watcherCount stays at 0 for that watcher */ }
}

const debouncedState = debounce(emitVeraState, 250);
const debouncedLog   = debounce(emitNewLogLines, 250);
const debouncedEvents = debounce(emitToolCallEvents, 250);
const debouncedBusLog = debounce(emitBusLogAsToolCalls, 250);

addWatcher(path.dirname(VERA_STATE), (_, f) => f === 'state.json' && debouncedState());
addWatcher(path.dirname(VERA_LOG),   (_, f) => f === 'vera.log'   && debouncedLog());
addWatcher(path.dirname(EVENTS_JSONL), (_, f) => f === 'events.jsonl' && debouncedEvents());
addWatcher(path.dirname(BUS_LOG),      (_, f) => f === 'bus.log'      && debouncedBusLog());
addWatcher(path.join(OS_ROOT, 'data'),      (_, f) => f && emitProductWrite(path.join('data', f)), { recursive: true });
addWatcher(path.join(OS_ROOT, 'workspace'), (_, f) => f && emitProductWrite(path.join('workspace', f)), { recursive: true });

setInterval(emitSystemLoad, 30_000);
setInterval(emitVeraState,  60_000); // heartbeat so "last pass Xm ago" stays fresh

// Initialize log/events offsets to EOF — only stream new lines, not history.
try { logOffset = fs.statSync(VERA_LOG).size; } catch { logOffset = 0; }

// Backfill toolCallRingBuffer/runTracker from the tail of events.jsonl before
// pinning eventsOffset to EOF, so a freshly (re)started bridge shows recent
// chains immediately instead of an empty signal-chain view until new events
// happen to arrive. Historical, not live — no broadcast (no SSE clients are
// connected yet at process startup). Reads at most the last 64KB, matching
// this file's existing tail-reading convention (emitToolCallEvents et al).
try {
  const size = fs.statSync(EVENTS_JSONL).size;
  const start = Math.max(0, size - 64 * 1024);
  if (size > start) {
    const fd = fs.openSync(EVENTS_JSONL, 'r');
    const buf = Buffer.alloc(size - start);
    fs.readSync(fd, buf, 0, buf.length, start);
    fs.closeSync(fd);
    for (const line of buf.toString('utf8').split('\n')) {
      const event = parseEventLine(line);
      if (!event) continue;
      runTracker.onEvent(event);
      const id = ++logLineId;
      toolCallRingBuffer.push({ id, data: event });
      if (toolCallRingBuffer.length > MAX_RING_BUFFER) toolCallRingBuffer.shift();
    }
  }
  eventsOffset = size; // live tailer picks up only genuinely new lines from here
} catch { eventsOffset = 0; }

try { busLogOffset = fs.statSync(BUS_LOG).size; } catch { busLogOffset = 0; }

server.listen(PORT, '127.0.0.1', () => {
  console.log(`[agentic-bridge] listening on 127.0.0.1:${PORT} (localhost only)`);
});
