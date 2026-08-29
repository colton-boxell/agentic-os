import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildStreamNet } from '../../server/streamnet.mjs';

async function makeOsRoot() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'streamnet-traffic-'));
  await fsp.mkdir(path.join(dir, 'system/bus'), { recursive: true });
  await fsp.mkdir(path.join(dir, 'data/finance'), { recursive: true });
  // Deliberately no workspace/research_synthesis/marketing/analytics/ dir at all —
  // matches this repo's actual current state (no GA4/gates snapshots generated yet).
  await fsp.writeFile(path.join(dir, 'system/manifest.json'), JSON.stringify({ agents: {} }));

  const period = { revenue: 0, expected: 0, cost: 0, net: 0 };
  await fsp.writeFile(
    path.join(dir, 'data/finance/streams_pnl.json'),
    JSON.stringify({
      generated: '2026-08-28T00:00:00-06:00',
      streams: { website_leads: { '30d': period, ytd: period, lifetime: period } },
      total: null,
    }),
  );
  return dir;
}

test('missing GA4/daily-views/gates files degrade to null fields, not thrown errors', async () => {
  const osRoot = await makeOsRoot();

  const result = await buildStreamNet(osRoot);

  assert.equal(result.traffic.ga4, null);
  assert.equal(result.traffic.dailyViews, null);
  assert.equal(result.gates, null);
  // crm ledger is also absent in this fixture — should degrade to all-zero
  // counts rather than throwing, same posture as the GA4/gates handling.
  assert.deepEqual(Object.values(result.crm).every((n) => n === 0), true);
});
