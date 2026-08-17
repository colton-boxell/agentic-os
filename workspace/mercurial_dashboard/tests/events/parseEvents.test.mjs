import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseEventLine, parseBusLogLine, RunTracker, buildChainsFromEvents } from '../../server/events.mjs';

test('parseEventLine parses a valid JSONL line', () => {
  const line = JSON.stringify({
    ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'sales.analyst',
    op: 'infer', outcome: 'ok', detail: 'attempt=1', seq: 2,
  });
  const parsed = parseEventLine(line);
  assert.equal(parsed.run_id, 'r1');
  assert.equal(parsed.op, 'infer');
});

test('parseEventLine returns null for malformed JSON', () => {
  assert.equal(parseEventLine('not json'), null);
  assert.equal(parseEventLine(''), null);
});

test('parseBusLogLine parses the tab-delimited bus.log format with run_id', () => {
  const line = '2026-07-26T07:00:01.580833-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=id=x from=a to=b\trun_id=r2';
  const parsed = parseBusLogLine(line);
  assert.equal(parsed.run_id, 'r2');
  assert.equal(parsed.agent, 'bus');
  assert.equal(parsed.op, 'emit');
  assert.equal(parsed.outcome, 'ok');
});

test('parseBusLogLine returns null when run_id is absent (uninstrumented sender)', () => {
  const line = '2026-07-26T07:00:01.580833-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=id=x';
  assert.equal(parseBusLogLine(line), null);
});

test('RunTracker tracks an open run after run_start and closes it on run_end', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'sales.analyst', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('sales.analyst', Date.parse('2026-07-26T10:00:05-06:00'));
  assert.equal(active, 'r1');

  tracker.onEvent({ ts: '2026-07-26T10:00:10-06:00', run_id: 'r1', agent: 'sales.analyst', op: 'run_end', outcome: 'ok', seq: 5 });
  const afterEnd = tracker.activeRunFor('sales.analyst', Date.parse('2026-07-26T10:00:11-06:00'));
  assert.equal(afterEnd, null);
});

test('RunTracker picks the most recently started run when multiple are open for the same agent', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'sales.analyst', op: 'run_start', outcome: 'ok', seq: 1 });
  tracker.onEvent({ ts: '2026-07-26T10:00:05-06:00', run_id: 'r2', agent: 'sales.analyst', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('sales.analyst', Date.parse('2026-07-26T10:00:06-06:00'));
  assert.equal(active, 'r2');
});

// ── Finding 2: write-attribution agent-id namespace reconciliation ──────────

test('RunTracker.activeRunFor matches exact project-name self-mint (e.g. amazon_storefront)', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'amazon_storefront', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('amazon_storefront', Date.parse('2026-07-26T10:00:05-06:00'));
  assert.equal(active, 'r1');
});

test('RunTracker.activeRunFor matches a Vera-launched dotted manifest id via the agentProjectMap', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'sales.analyst', op: 'run_start', outcome: 'ok', seq: 1 });
  const agentProjectMap = { 'sales.analyst': 'sales' };
  const active = tracker.activeRunFor('sales', Date.parse('2026-07-26T10:00:05-06:00'), agentProjectMap);
  assert.equal(active, 'r1');
});

test('RunTracker.activeRunFor matches a cron self-minted basename via the <project>_ prefix convention', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'sales_scout_run', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('sales', Date.parse('2026-07-26T10:00:05-06:00'));
  assert.equal(active, 'r1');
});

test('RunTracker.activeRunFor returns null for a genuinely unrelated agent/project pair (never fabricate)', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'finance_weekly_run', op: 'run_start', outcome: 'ok', seq: 1 });
  const agentProjectMap = { 'sales.analyst': 'sales' };
  const active = tracker.activeRunFor('sales', Date.parse('2026-07-26T10:00:05-06:00'), agentProjectMap);
  assert.equal(active, null);
});

test('buildChainsFromEvents gives every roster agent an entry, even with no events', () => {
  const chains = buildChainsFromEvents([], ['sales.analyst', 'storefront.scout']);
  assert.deepEqual(chains.get('sales.analyst'), { ops: [], lastEventAt: null });
  assert.deepEqual(chains.get('storefront.scout'), { ops: [], lastEventAt: null });
});

test('buildChainsFromEvents builds an agent\'s ops in first-seen order', () => {
  const events = [
    { ts: '2026-07-30T10:00:00-06:00', agent: 'sales.analyst', op: 'run_start' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'sales.analyst', op: 'infer' },
    { ts: '2026-07-30T10:00:02-06:00', agent: 'sales.analyst', op: 'write' },
  ];
  const chains = buildChainsFromEvents(events, ['sales.analyst']);
  assert.deepEqual(chains.get('sales.analyst').ops, ['run_start', 'infer', 'write']);
  assert.equal(chains.get('sales.analyst').lastEventAt, '2026-07-30T10:00:02-06:00');
});

test('buildChainsFromEvents orders by ts, not input array order', () => {
  const events = [
    { ts: '2026-07-30T10:00:02-06:00', agent: 'sales.analyst', op: 'write' },
    { ts: '2026-07-30T10:00:00-06:00', agent: 'sales.analyst', op: 'run_start' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'sales.analyst', op: 'infer' },
  ];
  const chains = buildChainsFromEvents(events, ['sales.analyst']);
  assert.deepEqual(chains.get('sales.analyst').ops, ['run_start', 'infer', 'write']);
});

test('buildChainsFromEvents drops events for agents outside the roster', () => {
  const events = [{ ts: '2026-07-30T10:00:00-06:00', agent: 'unknown.ghost', op: 'infer' }];
  const chains = buildChainsFromEvents(events, ['sales.analyst']);
  assert.equal(chains.has('unknown.ghost'), false);
  assert.deepEqual(chains.get('sales.analyst'), { ops: [], lastEventAt: null });
});

test('buildChainsFromEvents does not duplicate a repeated op', () => {
  const events = [
    { ts: '2026-07-30T10:00:00-06:00', agent: 'sales.analyst', op: 'infer' },
    { ts: '2026-07-30T10:00:01-06:00', agent: 'sales.analyst', op: 'infer' },
  ];
  const chains = buildChainsFromEvents(events, ['sales.analyst']);
  assert.deepEqual(chains.get('sales.analyst').ops, ['infer']);
});

test('buildChainsFromEvents attributes a project-dir-name write event to its roster agent via agentProjectMap', () => {
  const events = [{ ts: '2026-07-30T10:00:00-06:00', agent: 'sales', op: 'write' }];
  const agentProjectMap = { 'sales.analyst': 'sales' };
  const chains = buildChainsFromEvents(events, ['sales.analyst'], agentProjectMap);
  assert.deepEqual(chains.get('sales.analyst').ops, ['write']);
});

test('buildChainsFromEvents does not attribute a project-dir-name event when agentProjectMap is omitted (backward compatible)', () => {
  const events = [{ ts: '2026-07-30T10:00:00-06:00', agent: 'sales', op: 'write' }];
  const chains = buildChainsFromEvents(events, ['sales.analyst']);
  assert.deepEqual(chains.get('sales.analyst'), { ops: [], lastEventAt: null });
});
