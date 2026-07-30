import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseEventLine, parseBusLogLine, RunTracker } from '../../server/events.mjs';

test('parseEventLine parses a valid JSONL line', () => {
  const line = JSON.stringify({
    ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya',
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
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:05-06:00'));
  assert.equal(active, 'r1');

  tracker.onEvent({ ts: '2026-07-26T10:00:10-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_end', outcome: 'ok', seq: 5 });
  const afterEnd = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:11-06:00'));
  assert.equal(afterEnd, null);
});

test('RunTracker picks the most recently started run when multiple are open for the same agent', () => {
  const tracker = new RunTracker();
  tracker.onEvent({ ts: '2026-07-26T10:00:00-06:00', run_id: 'r1', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  tracker.onEvent({ ts: '2026-07-26T10:00:05-06:00', run_id: 'r2', agent: 'career.priya', op: 'run_start', outcome: 'ok', seq: 1 });
  const active = tracker.activeRunFor('career.priya', Date.parse('2026-07-26T10:00:06-06:00'));
  assert.equal(active, 'r2');
});
