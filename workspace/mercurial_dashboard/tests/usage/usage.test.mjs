import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countLinesInWindow } from '../../server/usage.mjs';

test('counts only log lines within the window', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const lines = [
    '2026-07-18T10:00:00Z INFO ran',   // in window
    '2026-07-01T10:00:00Z INFO ran',   // in window (18 days)
    '2026-05-01T10:00:00Z INFO ran',   // out (79 days)
    'garbage-no-timestamp',            // ignored
  ];
  const { count, lastTs } = countLinesInWindow(lines, now, 30);
  assert.equal(count, 2);
  assert.equal(lastTs, '2026-07-18T10:00:00Z');
});

test('all lines older than window: count=0, lastTs=null (I1)', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const lines = [
    '2026-05-01T10:00:00Z INFO ran',   // 79 days ago — out of 30-day window
    '2026-04-01T10:00:00Z INFO ran',   // 109 days ago — out
  ];
  const { count, lastTs } = countLinesInWindow(lines, now, 30);
  assert.equal(count, 0);
  assert.equal(lastTs, null);
});

test('non-leading timestamp is ignored (m1)', () => {
  const now = new Date('2026-07-19T00:00:00Z').getTime();
  const lines = [
    'ERROR 2026-07-18T10:00:00Z something went wrong',  // timestamp not leading — must be ignored
    '2026-07-17T08:00:00Z INFO normal line',            // leading timestamp — counted
  ];
  const { count, lastTs } = countLinesInWindow(lines, now, 30);
  assert.equal(count, 1);
  assert.equal(lastTs, '2026-07-17T08:00:00Z');
});
