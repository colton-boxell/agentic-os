import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildActivity } from '../../server/activity.mjs';

async function writeEvents(lines) {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'activity-'));
  const file = path.join(dir, 'events.jsonl');
  await fsp.writeFile(file, lines.map((l) => JSON.stringify(l)).join('\n') + '\n');
  return file;
}

test('buildActivity pairs run_start/run_end into runs and per-agent stats', async () => {
  const now = Date.parse('2026-09-03T12:00:00-06:00');
  const file = await writeEvents([
    { ts: '2026-09-03T11:00:00-06:00', run_id: 'r1', agent: 'sales.social', op: 'run_start', outcome: 'ok', seq: 1 },
    { ts: '2026-09-03T11:00:05-06:00', run_id: 'r1', agent: 'sales.social', op: 'run_end', outcome: 'ok', seq: 2 },
    { ts: '2026-09-03T11:30:00-06:00', run_id: 'r2', agent: 'sales.social', op: 'run_start', outcome: 'ok', seq: 1 },
    { ts: '2026-09-03T11:30:10-06:00', run_id: 'r2', agent: 'sales.social', op: 'run_end', outcome: 'error', seq: 2 },
    // unpaired run_start (still open) must not appear in runs or stats
    { ts: '2026-09-03T11:59:00-06:00', run_id: 'r3', agent: 'sales.social', op: 'run_start', outcome: 'ok', seq: 1 },
  ]);

  const result = await buildActivity(file, now);

  assert.equal(result.runs.length, 2);
  assert.equal(result.runs[0].durationS, 5);
  assert.equal(result.runs[1].outcome, 'error');

  assert.equal(result.agentStats.length, 1);
  const stats = result.agentStats[0];
  assert.equal(stats.agent, 'sales.social');
  assert.equal(stats.runCount, 2);
  assert.equal(stats.errorRate, 0.5);
  assert.equal(stats.medianDurationS, (5 + 10) / 2);

  // one run_start fell in the same UTC-shifted hour bucket both times (11:00 and 11:30 -> same hour)
  const bucketCounts = result.heatmap.reduce((sum, b) => sum + b.count, 0);
  assert.equal(bucketCounts, 3); // r1, r2, r3 all had run_start events
});

test('buildActivity drops events outside the retention windows', async () => {
  const now = Date.parse('2026-09-03T12:00:00-06:00');
  const file = await writeEvents([
    { ts: '2026-01-01T00:00:00-06:00', run_id: 'old', agent: 'watchdog', op: 'run_start', outcome: 'ok', seq: 1 },
    { ts: '2026-01-01T00:00:01-06:00', run_id: 'old', agent: 'watchdog', op: 'run_end', outcome: 'ok', seq: 2 },
    'not json',
    '',
  ]);

  const result = await buildActivity(file, now);

  assert.equal(result.runs.length, 0);
  assert.equal(result.agentStats.length, 0);
  assert.equal(result.heatmap.length, 0);
});
