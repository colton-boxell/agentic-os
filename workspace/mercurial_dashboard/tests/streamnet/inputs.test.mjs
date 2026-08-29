import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildStreamNet } from '../../server/streamnet.mjs';

async function makeOsRoot() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'streamnet-inputs-'));
  await fsp.mkdir(path.join(dir, 'system/bus'), { recursive: true });
  await fsp.mkdir(path.join(dir, 'data/finance'), { recursive: true });
  await fsp.writeFile(path.join(dir, 'system/manifest.json'), JSON.stringify({ agents: {} }));

  const period = { revenue: 0, expected: 0, cost: 0, net: 0 };
  const streams = {};
  for (const id of ['website_leads', 'gym_management', 'chinook_brief', 'products', 'platform']) {
    streams[id] = { '30d': period, ytd: period, lifetime: { ...period, net: id === 'chinook_brief' ? 42 : 0 } };
  }
  await fsp.writeFile(
    path.join(dir, 'data/finance/streams_pnl.json'),
    JSON.stringify({ generated: '2026-08-28T00:00:00-06:00', streams, total: null }),
  );
  return dir;
}

test('inputs marks the known-inactive stream (products) active:false and others active:true', async () => {
  const osRoot = await makeOsRoot();
  const { inputs } = await buildStreamNet(osRoot);

  const byId = Object.fromEntries(inputs.map((i) => [i.id, i]));
  assert.equal(byId.products.active, false);
  assert.equal(byId.website_leads.active, true);
  assert.equal(byId.chinook_brief.active, true);
  // platform is a cost-only stream but still an input node (excluded only from outputs).
  assert.equal(byId.platform.active, true);
  // 'other' is excluded from inputs entirely (never written by ledger.py's report()).
  assert.equal(byId.other, undefined);
});
