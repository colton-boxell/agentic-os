import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildPipeline } from '../../server/pipeline.mjs';

// Same date-key convention as pipeline.mjs (America/Edmonton calendar day,
// matching the OS's own cron/ledger timezone) so fixture files land on
// exactly the dates buildPipeline will look for.
function isoDate(d) { return d.toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' }); }
const TODAY = isoDate(new Date());
const YESTERDAY = isoDate(new Date(Date.now() - 24 * 3600 * 1000));
const MISSING_DAY = isoDate(new Date(Date.now() - 10 * 24 * 3600 * 1000));

async function write(dir, rel, content) {
  const p = path.join(dir, rel);
  await fsp.mkdir(path.dirname(p), { recursive: true });
  await fsp.writeFile(p, content);
}

async function makeOsRoot() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'pipeline-'));

  await write(dir, 'workspace/research_synthesis/intel/feeds.yaml',
    'feeds:\n  - url: "https://a"\n  - url: "https://b"\n');

  // TODAY: full chain through brief, but publish never happened.
  await write(dir, `system/bus/engineering.orion/processed/re-orion-fetch-1-1.json`, '{}');
  await write(dir, `data/research/orion/${TODAY}.md`, '## item one\n\n## item two\n');
  await write(dir, `workspace/chinook_site/src/content/daily/${TODAY}.md`, '# post');
  await write(dir, `workspace/research_synthesis/marketing/social_media/queue/${TODAY}.json`, '{}');
  await write(dir, `data/system/health_report/nightly_${TODAY}.md`, '# nightly');
  // approve/publish deliberately absent for TODAY.

  // YESTERDAY: fully complete including publish + views + a sale.
  await write(dir, `data/research/orion/${YESTERDAY}.md`, '## only item\n');
  await write(dir, `workspace/chinook_site/src/content/daily/${YESTERDAY}.md`, '# post');
  await write(dir, `workspace/research_synthesis/marketing/social_media/queue/${YESTERDAY}.json`, '{}');
  await write(dir, `data/system/health_report/nightly_${YESTERDAY}.md`, '# nightly');
  await write(dir, `workspace/research_synthesis/marketing/social_media/queue/${YESTERDAY}.approved`, '');
  await write(dir, `workspace/research_synthesis/marketing/social_media/queue/${YESTERDAY}.posted`, '');
  await write(dir, `workspace/research_synthesis/marketing/social_media/queue/${YESTERDAY}.posted.linkedin`, '');
  await write(dir, `workspace/research_synthesis/marketing/analytics/daily_views_${YESTERDAY}.json`,
    JSON.stringify({ date: YESTERDAY, chinook_views: 7, payhip_views: 1, social_views: 2 }));
  await write(dir, 'workspace/research_synthesis/marketing/analytics/sales.json', JSON.stringify([
    { received_at: `${YESTERDAY}T09:00:00 MDT`, product_name: 'Chinook Brief', price: '10.00', currency: 'USD', purchase_id: 'p1' },
  ]));

  // MISSING_DAY: nothing at all — real gap, e.g. the actual 08-28/08-30 orion gaps.

  return dir;
}

test('stages come back in the fixed pipeline order with labels/agents attached', async () => {
  const osRoot = await makeOsRoot();
  const result = await buildPipeline(osRoot, { days: 14 });

  assert.deepEqual(result.stages.map((s) => s.id),
    ['feeds', 'ren', 'orion', 'editor', 'brief', 'approve', 'publish', 'views', 'revenue']);
  assert.equal(result.stages.find((s) => s.id === 'orion').agents[0], 'engineering.orion');
  assert.equal(result.today, TODAY);
});

test('a partial day (brief present, publish absent) reports each stage truthfully', async () => {
  const osRoot = await makeOsRoot();
  const result = await buildPipeline(osRoot, { days: 14 });

  const byId = Object.fromEntries(result.stages.map((s) => [s.id, s]));
  assert.equal(byId.orion.ok, true);
  assert.equal(byId.orion.count, 2); // two "## " headings in the fixture digest
  assert.equal(byId.brief.ok, true);
  assert.equal(byId.approve.ok, false);
  assert.equal(byId.publish.ok, false);
});

test('a fully missing day reports every stage false, not throwing', async () => {
  const osRoot = await makeOsRoot();
  const result = await buildPipeline(osRoot, { days: 14 });

  const missing = result.days.find((d) => d.date === MISSING_DAY);
  assert.ok(missing, 'missing-day fixture date should be within the 14-day window');
  for (const id of ['orion', 'editor', 'brief', 'approve', 'publish', 'views', 'revenue']) {
    assert.equal(missing.stages[id].ok, false, `${id} should be false on a day with no evidence`);
  }
  // feeds is static config, not per-day evidence — stays true even on a day
  // with no other activity.
  assert.equal(missing.stages.feeds.ok, true);
});

test('a completed day reports publish platforms and the matching sale', async () => {
  const osRoot = await makeOsRoot();
  const result = await buildPipeline(osRoot, { days: 14 });

  const y = result.days.find((d) => d.date === YESTERDAY);
  assert.equal(y.stages.publish.ok, true);
  assert.equal(y.stages.publish.detail, 'linkedin');
  assert.equal(y.stages.views.count, 7);
  assert.equal(y.stages.revenue.ok, true);
  assert.equal(y.stages.revenue.count, 1);
});

test('days array is capped at the requested window size', async () => {
  const osRoot = await makeOsRoot();
  const result = await buildPipeline(osRoot, { days: 5 });
  assert.equal(result.days.length, 5);
  assert.equal(result.days.at(-1).date, TODAY);
});
