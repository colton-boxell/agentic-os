import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildStreamNet } from '../../server/streamnet.mjs';

async function makeOsRoot() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'streamnet-outputs-'));
  await fsp.mkdir(path.join(dir, 'system/bus'), { recursive: true });
  await fsp.mkdir(path.join(dir, 'data/finance'), { recursive: true });
  await fsp.writeFile(path.join(dir, 'system/manifest.json'), JSON.stringify({ agents: {} }));

  const period = { revenue: 0, expected: 0, cost: 0, net: 0 };
  const streams = {};
  for (const id of ['website_leads', 'gym_management', 'chinook_brief', 'products', 'platform', 'other']) {
    streams[id] = { '30d': period, ytd: period, lifetime: { ...period, net: 5 } };
  }
  await fsp.writeFile(
    path.join(dir, 'data/finance/streams_pnl.json'),
    JSON.stringify({ generated: '2026-08-28T00:00:00-06:00', streams, total: null }),
  );
  return dir;
}

test('outputs never includes a platform (or other) entry, and carries net + chinook_brief traffic', async () => {
  const osRoot = await makeOsRoot();
  const { outputs } = await buildStreamNet(osRoot);

  const ids = outputs.map((o) => o.id);
  assert.ok(!ids.includes('platform'), 'platform is cost-only, never an output');
  assert.ok(!ids.includes('other'), 'other is excluded from every taxonomy consumer');
  assert.ok(ids.includes('website_leads'));

  const chinook = outputs.find((o) => o.id === 'chinook_brief');
  assert.equal(chinook.net, 5);
  assert.ok('traffic' in chinook, 'chinook_brief carries the traffic sub-object');

  const websiteLeads = outputs.find((o) => o.id === 'website_leads');
  assert.ok(!('traffic' in websiteLeads), 'traffic sub-object is chinook_brief-only');
});
