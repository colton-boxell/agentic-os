import { test } from 'node:test';
import assert from 'node:assert/strict';
import { computeWeights } from '../../src/components/hub/NeuralField/weights.ts';

test('busier + more recent agent gets the higher weight, normalized to 1', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const usage = [
    { agentId: 'hot',  count: 100, lastTs: '2026-07-18T00:00:00Z' }, // recent, busy
    { agentId: 'cold', count: 2,   lastTs: '2026-06-01T00:00:00Z' }, // old, quiet
  ];
  const w = computeWeights(usage, now);
  assert.ok(w.get('hot') > w.get('cold'));
  assert.equal(Math.max(...w.values()), 1);   // normalized
  assert.ok(w.get('cold') >= 0);
});
