// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  classifyFreshness,
  classifyFreshnessList,
  thresholdFor,
} from '../../src/components/streamnet/freshnessBadge.ts';

const HOUR = 60 * 60;
const DAY = 24 * HOUR;

test('continuous sources (manifest, bus) use a 1h threshold', () => {
  assert.equal(thresholdFor('manifest'), HOUR);
  assert.equal(thresholdFor('bus'), HOUR);

  assert.equal(
    classifyFreshness({ source: 'manifest', generatedAt: null, ageSeconds: 30 * 60 }).state,
    'fresh',
  );
  assert.equal(
    classifyFreshness({ source: 'bus', generatedAt: null, ageSeconds: 2 * HOUR }).state,
    'stale',
  );
});

test('weekly sources (finance, crm, ga4_weekly) use a 14d threshold, not the continuous one', () => {
  for (const source of ['finance', 'crm', 'ga4_weekly']) {
    assert.equal(thresholdFor(source), 14 * DAY);
    // 6 days old: well within a weekly cadence, must read fresh even though
    // it would be "stale" under the 1h continuous threshold.
    assert.equal(
      classifyFreshness({ source, generatedAt: null, ageSeconds: 6 * DAY }).state,
      'fresh',
    );
    // 20 days old: missed two weekly runs, genuinely stale.
    assert.equal(
      classifyFreshness({ source, generatedAt: null, ageSeconds: 20 * DAY }).state,
      'stale',
    );
  }
});

test('an unrecognized source falls back to the weekly threshold', () => {
  assert.equal(thresholdFor('unknown_source'), 14 * DAY);
});

test('missing ageSeconds (source never generated) classifies as stale, not fresh', () => {
  assert.equal(
    classifyFreshness({ source: 'crm', generatedAt: null, ageSeconds: null }).state,
    'stale',
  );
});

test('finance stale:true (regenerationFailed latch) classifies as stuck, distinct from stale', () => {
  const stuck = classifyFreshness({
    source: 'finance',
    generatedAt: new Date().toISOString(),
    ageSeconds: 5, // fresh by age alone — the latch still wins
    stale: true,
  });
  assert.equal(stuck.state, 'stuck');
});

test('classifyFreshnessList classifies each entry against its own source threshold', () => {
  const entries = [
    { source: 'manifest', generatedAt: null, ageSeconds: 10 },
    { source: 'bus', generatedAt: null, ageSeconds: 3 * HOUR },
    { source: 'finance', generatedAt: null, ageSeconds: 5, stale: true },
    { source: 'crm', generatedAt: null, ageSeconds: 3 * DAY },
    { source: 'ga4_weekly', generatedAt: null, ageSeconds: 30 * DAY },
    { source: 'daily_views', generatedAt: null, ageSeconds: 12 * HOUR },
  ];
  const states = classifyFreshnessList(entries).map((c) => c.state);
  assert.deepEqual(states, ['fresh', 'stale', 'stuck', 'fresh', 'stale', 'fresh']);
});
