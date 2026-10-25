/**
 * pipeline.mjs — pure data-assembly helper for the neural-hub "pipeline
 * spine" (hub tab). Follows the streamnet.mjs convention: exported pure
 * functions plus one osRoot-parameterized assembly entry point
 * (buildPipeline), no HTTP handling, unit-testable without a running server.
 *
 * The spine is the real daily chain from Orion's RSS ingest through to
 * revenue, evidenced entirely by files this OS already writes on its own
 * 06:00-07:20 MT cron block (see workspace/mercurial_dashboard/PATTERNS.md
 * and system/crontab.active's "Chain" comment):
 *
 *   feeds -> ren -> orion -> editor -> brief -> approve -> publish -> views -> revenue
 *
 * Single top-level export:
 *   buildPipeline(osRoot, { days }) -> { today, stages, days }
 */

import fsp  from 'node:fs/promises';
import path from 'node:path';
import YAML from 'yaml';

const DEFAULT_OS_ROOT = process.env.OS_ROOT ?? '/opt/data/agentic-os-root';
const DEFAULT_DAYS = 14; // cap per dashboard-add-panel skill's payload-size rule

const readJSONOrNull = async (p) => {
  try { return JSON.parse(await fsp.readFile(p, 'utf8')); } catch { return null; }
};

/** Which manifest agents own each stage — drawn from system/manifest.json's
 *  real project assignments (research_synthesis/chinook_site/orchestrator/
 *  platform_accounting), not invented. Stages with no dedicated agent
 *  (feeds/views/revenue) get an empty list. */
export const STAGE_AGENTS = {
  feeds:   [],
  ren:     ['devops.network_coordinator'],
  orion:   ['engineering.orion'],
  editor:  ['engineering.editor', 'engineering.chinook_editor'],
  brief:   ['executive.chief_of_staff'],
  approve: ['executive.orchestrator'],
  publish: ['engineering.chinook_publisher', 'sales.social'],
  views:   [],
  revenue: ['finance.controller', 'finance.cfo'],
};

const STAGE_LABELS = {
  feeds: 'Feeds', ren: 'Ren', orion: 'Orion', editor: 'Editor', brief: 'Brief',
  approve: 'Approve', publish: 'Publish', views: 'Views', revenue: 'Revenue',
};

// The OS's own "today" is America/Edmonton, not UTC (crontab, ledger.py,
// agentic-bridge.mjs's /api/health all agree on this) — a plain
// toISOString().slice(0,10) rolls over ~6-7h too early and would show
// yesterday's freshly-written files as "missing today" for most of the
// evening. en-CA locale formats as YYYY-MM-DD directly.
function dateStr(d) { return d.toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' }); }

/** The last `n` calendar dates (UTC), oldest first, ending today. */
function last(n) {
  const out = [];
  const today = new Date();
  for (let i = n - 1; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(d.getDate() - i);
    out.push(dateStr(d));
  }
  return out;
}

async function statOrNull(p) {
  try { return await fsp.stat(p); } catch { return null; }
}

/** feeds: static config, not dated — same for every day. Count = number of
 *  feeds.yaml entries so the node still shows something real, not a fake 1. */
async function checkFeeds(osRoot) {
  const p = path.join(osRoot, 'workspace/research_synthesis/intel/feeds.yaml');
  try {
    const doc = YAML.parse(await fsp.readFile(p, 'utf8'));
    const count = Array.isArray(doc?.feeds) ? doc.feeds.length : 0;
    return { ok: count > 0, at: null, count, detail: `${count} RSS feeds configured` };
  } catch {
    return { ok: false, at: null, count: 0, detail: null };
  }
}

/** ren: Ren's reply lands as system/bus/engineering.orion/processed/re-orion-fetch-*.json
 *  (see network_coordinator/daemon.py). Group the processed dir once by the
 *  UTC date of each file's mtime, then look up per requested date — cheaper
 *  than a readdir+stat per day. */
async function scanRenByDate(osRoot) {
  const dir = path.join(osRoot, 'system/bus/engineering.orion/processed');
  const byDate = new Map();
  let entries = [];
  try { entries = await fsp.readdir(dir); } catch { return byDate; }
  for (const name of entries) {
    if (!name.startsWith('re-orion-fetch-')) continue;
    const st = await statOrNull(path.join(dir, name));
    if (!st) continue;
    const d = dateStr(st.mtime);
    const list = byDate.get(d) ?? [];
    list.push(st.mtime.toISOString());
    byDate.set(d, list);
  }
  return byDate;
}

function checkRenForDate(renByDate, date) {
  const hits = renByDate.get(date) ?? [];
  if (hits.length === 0) return { ok: false, at: null, count: 0, detail: null };
  const at = hits.sort().at(-1);
  return { ok: true, at, count: hits.length, detail: `${hits.length} Ren fetch replies` };
}

/** orion: data/research/orion/<date>.md, count = number of `## ` item headings. */
async function checkOrion(osRoot, date) {
  const p = path.join(osRoot, `data/research/orion/${date}.md`);
  const st = await statOrNull(p);
  if (!st) return { ok: false, at: null, count: 0, detail: null };
  let count = 0;
  try {
    const text = await fsp.readFile(p, 'utf8');
    count = (text.match(/^## /gm) ?? []).length;
  } catch { /* stat succeeded but read failed — leave count 0 */ }
  return { ok: true, at: st.mtime.toISOString(), count, detail: `${count} digest items` };
}

/** editor: needs BOTH the chinook daily post and the social queue for that
 *  date — chinook_daily.py writes both in one run, so a partial pair means a
 *  genuinely partial/failed run, not "still in progress". */
async function checkEditor(osRoot, date) {
  const postPath  = path.join(osRoot, `workspace/chinook_site/src/content/daily/${date}.md`);
  const queuePath = path.join(osRoot, `workspace/research_synthesis/marketing/social_media/queue/${date}.json`);
  const [postSt, queueSt] = await Promise.all([statOrNull(postPath), statOrNull(queuePath)]);
  const ok = !!postSt && !!queueSt;
  const at = ok ? [postSt.mtime, queueSt.mtime].sort((a, b) => b - a)[0].toISOString() : null;
  return {
    ok, at, count: ok ? 2 : (postSt || queueSt ? 1 : 0),
    detail: ok ? 'daily post + social queue' : postSt ? 'post only (queue missing)' : queueSt ? 'queue only (post missing)' : null,
  };
}

/** brief: nightly health report — brief_body.py's actual output artifact. */
async function checkBrief(osRoot, date) {
  const p = path.join(osRoot, `data/system/health_report/nightly_${date}.md`);
  const st = await statOrNull(p);
  return st
    ? { ok: true, at: st.mtime.toISOString(), count: 1, detail: 'nightly health report + Telegram brief' }
    : { ok: false, at: null, count: 0, detail: null };
}

/** approve: the one human-in-the-loop stage — a Telegram reply, not automation. */
async function checkApprove(osRoot, date) {
  const p = path.join(osRoot, `workspace/research_synthesis/marketing/social_media/queue/${date}.approved`);
  const st = await statOrNull(p);
  return st
    ? { ok: true, at: st.mtime.toISOString(), count: 1, detail: 'approved via Telegram' }
    : { ok: false, at: null, count: 0, detail: null };
}

/** publish: .posted plus which platforms actually went out. */
async function checkPublish(osRoot, date) {
  const base = path.join(osRoot, `workspace/research_synthesis/marketing/social_media/queue/${date}`);
  const [postedSt, li, bs] = await Promise.all([
    statOrNull(`${base}.posted`),
    statOrNull(`${base}.posted.linkedin`),
    statOrNull(`${base}.posted.bluesky`),
  ]);
  if (!postedSt) return { ok: false, at: null, count: 0, detail: null };
  const platforms = [li && 'linkedin', bs && 'bluesky'].filter(Boolean);
  return {
    ok: true, at: postedSt.mtime.toISOString(), count: platforms.length,
    detail: platforms.length ? platforms.join(' + ') : 'posted (no platform markers)',
  };
}

/** views: same-day daily_views_<date>.json, count = chinook_views. */
async function checkViews(osRoot, date) {
  const data = await readJSONOrNull(path.join(osRoot, `workspace/research_synthesis/marketing/analytics/daily_views_${date}.json`));
  if (!data) return { ok: false, at: null, count: 0, detail: null };
  const count = data.chinook_views ?? 0;
  return { ok: true, at: null, count, detail: `${count} chinook views, ${data.payhip_views ?? 0} payhip, ${data.social_views ?? 0} social` };
}

/** revenue: sales.json entries whose received_at date matches. Genuinely $0
 *  most days — that is the honest, correct state (see sales.json in repo),
 *  not a bug in this stage. */
function checkRevenueForDate(sales, date) {
  const dayHits = sales.filter((s) => typeof s.received_at === 'string' && s.received_at.startsWith(date));
  if (dayHits.length === 0) return { ok: false, at: null, count: 0, detail: null };
  const total = dayHits.reduce((sum, s) => sum + (Number(s.price) || 0), 0);
  return {
    ok: true, at: dayHits.at(-1).received_at, count: dayHits.length,
    detail: `${dayHits.length} sale(s), ${dayHits[0].currency ?? 'USD'} ${total.toFixed(2)}`,
  };
}

async function stagesForDate(osRoot, date, ctx) {
  const [feeds, orion, editor, brief, approve, publish, views] = await Promise.all([
    checkFeeds(osRoot),
    checkOrion(osRoot, date),
    checkEditor(osRoot, date),
    checkBrief(osRoot, date),
    checkApprove(osRoot, date),
    checkPublish(osRoot, date),
    checkViews(osRoot, date),
  ]);
  return {
    feeds,
    ren: checkRenForDate(ctx.renByDate, date),
    orion,
    editor,
    brief,
    approve,
    publish,
    views,
    revenue: checkRevenueForDate(ctx.sales, date),
  };
}

export async function buildPipeline(osRoot = DEFAULT_OS_ROOT, { days = DEFAULT_DAYS } = {}) {
  const analyticsDir = path.join(osRoot, 'workspace/research_synthesis/marketing/analytics');
  const [renByDate, sales] = await Promise.all([
    scanRenByDate(osRoot),
    readJSONOrNull(path.join(analyticsDir, 'sales.json')).then((v) => v ?? []),
  ]);
  const ctx = { renByDate, sales };

  const dates = last(days);
  const perDay = await Promise.all(dates.map((date) => stagesForDate(osRoot, date, ctx)));

  const today = dates.at(-1);
  const todayStages = Object.keys(STAGE_LABELS).map((id) => ({
    id,
    label: STAGE_LABELS[id],
    agents: STAGE_AGENTS[id],
    ...perDay.at(-1)[id],
  }));

  return {
    today,
    stages: todayStages,
    days: dates.map((date, i) => ({ date, stages: perDay[i] })),
  };
}
