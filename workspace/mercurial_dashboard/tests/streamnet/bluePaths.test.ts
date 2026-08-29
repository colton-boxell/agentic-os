// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  bluePaths,
  crmPath,
  gateMarkers,
  trafficPath,
  CRM_LANE_Y,
  TRAFFIC_LANE_Y,
} from '../../src/components/streamnet/bluePaths.ts';
import { INPUT_X, OUTPUT_X, type LaidOutNode } from '../../src/components/streamnet/layeredLayout.ts';

// server/streamnet.mjs::getCrmStageCounts output shape, in crm.py STAGE_ORDER.
const crm = {
  lead: 87, cleared: 0, compliant: 0, specced: 0, built: 0, deployed: 0, earning: 0,
};

const ga4 = {
  sessions: '10',            // GA4 returns strings
  pageviews: '15',
  users: '5',
  referrers: [
    { source: '(direct)', sessions: '7' },
    { source: 'linkedin.com', sessions: '3' },
  ],
};

const gates = {
  referral_sessions_30d: 0,
  consecutive_daily_days: 4,
  daily_streak_target: 14,
  weekly_unlocked: false,
};

const outputs: LaidOutNode[] = [
  { id: 'website_leads', label: 'website_leads', pos: [OUTPUT_X, -3, 0] },
  { id: 'chinook_brief', label: 'chinook_brief', pos: [OUTPUT_X, 2.5, 0.4] },
];

test('crm stage counts map to sized nodes in the backend stage order', () => {
  const p = crmPath(crm);
  assert.equal(p.missing, false);
  assert.deepEqual(p.nodes.map((n) => n.id), [
    'crm.lead', 'crm.cleared', 'crm.compliant', 'crm.specced',
    'crm.built', 'crm.deployed', 'crm.earning',
  ]);
  // Stalled funnel: lead is the biggest, every other stage sits at the floor.
  assert.equal(p.nodes[0].value, 87);
  const [lead, ...rest] = p.nodes;
  for (const n of rest) {
    assert.equal(n.value, 0);
    assert.ok(n.scale < lead.scale, `${n.id} should be smaller than lead`);
    assert.equal(n.scale, rest[0].scale); // all empty stages equal
  }
  // Own lane, spanning the full input→output width.
  assert.ok(p.nodes.every((n) => n.pos[1] === CRM_LANE_Y));
  assert.equal(p.nodes[0].pos[0], INPUT_X);
  assert.equal(p.nodes[6].pos[0], OUTPUT_X);
});

test('scale is monotonic in count', () => {
  const p = crmPath({ a: 1, b: 4, c: 9 });
  assert.ok(p.nodes[0].scale < p.nodes[1].scale);
  assert.ok(p.nodes[1].scale < p.nodes[2].scale);
});

test('null crm is a missing-data state, not an empty funnel', () => {
  const p = crmPath(null);
  assert.equal(p.missing, true);
  assert.deepEqual(p.nodes, []);
  // ...and an all-zero-but-present funnel is NOT flagged missing.
  const zeros = crmPath({ lead: 0, cleared: 0 });
  assert.equal(zeros.missing, false);
  assert.equal(zeros.nodes.length, 2);
});

test('traffic path is sessions → pageviews → referrals, ending on chinook_brief', () => {
  const t = trafficPath({ ga4, dailyViews: null }, gates, outputs);
  assert.equal(t.missing, false);
  assert.deepEqual(t.nodes.map((n) => n.value), [10, 15, 3]); // (direct) excluded
  assert.deepEqual(t.nodes.map((n) => n.label), ['sessions 10', 'pageviews 15', 'referrals 3']);
  assert.equal(t.nodes[0].pos[1], TRAFFIC_LANE_Y);
  assert.deepEqual(t.nodes[2].pos, [OUTPUT_X, 2.5, 0.4]); // the real output node
});

test('missing ga4 (file absent) renders a dim ghost path, not a zero path', () => {
  const t = trafficPath({ ga4: null, dailyViews: { chinook_views: 0 } }, gates, outputs);
  assert.equal(t.missing, true);
  assert.equal(t.nodes.length, 3);
  assert.ok(t.nodes.every((n) => n.value === null));
  assert.ok(t.nodes.every((n) => n.label.endsWith('—')));
  // A real zero-traffic week is a different state.
  const zero = trafficPath({ ga4: { sessions: 0, pageviews: 0, referrers: [] } }, gates, outputs);
  assert.equal(zero.missing, false);
  assert.deepEqual(zero.nodes.map((n) => n.value), [0, 0, 0]);
});

test('null traffic entirely still yields three placeholder nodes', () => {
  const t = trafficPath(null, null, outputs);
  assert.equal(t.missing, true);
  assert.equal(t.nodes.length, 3);
  assert.equal(t.gatesMissing, true);
  assert.equal(t.gates.length, 3);
});

test('gate markers carry label + met state and sit along the path', () => {
  const positions: [number, number, number][] = [
    [INPUT_X, TRAFFIC_LANE_Y, 0], [0, TRAFFIC_LANE_Y, 0], [OUTPUT_X, 0, 0],
  ];
  const { gates: marks, gatesMissing } = gateMarkers(gates, positions);
  assert.equal(gatesMissing, false);
  assert.deepEqual(marks.map((m) => m.label), [
    'referrals 30d: 0', 'daily streak 4/14', 'weekly locked',
  ]);
  assert.deepEqual(marks.map((m) => m.met), [false, false, false]);
  // Markers land between the first and last path point.
  assert.ok(marks.every((m) => m.pos[0] > INPUT_X && m.pos[0] <= OUTPUT_X));

  const unlocked = gateMarkers(
    { referral_sessions_30d: 12, consecutive_daily_days: 14, daily_streak_target: 14, weekly_unlocked: true },
    positions,
  );
  assert.deepEqual(unlocked.gates.map((m) => m.met), [true, true, true]);
  assert.deepEqual(unlocked.gates.map((m) => m.label), [
    'referrals 30d: 12', 'daily streak 14/14', 'weekly unlocked',
  ]);
});

test('null gates label as no-data and never read as met', () => {
  const { gates: marks, gatesMissing } = gateMarkers(null, [[0, 0, 0], [1, 0, 0]]);
  assert.equal(gatesMissing, true);
  assert.ok(marks.every((m) => m.met === false));
  assert.ok(marks.every((m) => /no data/.test(m.label)));
});

test('bluePaths assembles both overlays from one payload', () => {
  const p = bluePaths({ crm, traffic: { ga4, dailyViews: null }, gates }, outputs);
  assert.equal(p.crm.nodes.length, 7);
  assert.equal(p.traffic.nodes.length, 3);
  assert.equal(p.traffic.gates.length, 3);
});
