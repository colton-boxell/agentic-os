import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { resolveColumn, loadOverlay, saveOverlay, pruneOverlay } from '../../server/kanban.mjs';

// ── resolveColumn ─────────────────────────────────────────────────────────────

const emptyOverlay = { overlay: {}, lastPruned: new Date().toISOString() };

test('checked card resolves to done regardless of overlay', () => {
  const card = { key: 'abc', text: 'x', checked: true, doneMarker: false };
  const overlay = { overlay: { abc: { column: 'in_progress', movedAt: new Date().toISOString() } }, lastPruned: '' };
  assert.equal(resolveColumn(card, overlay), 'done');
});

test('doneMarker card resolves to done regardless of overlay', () => {
  const card = { key: 'def', text: 'x', checked: false, doneMarker: true };
  const overlay = { overlay: { def: { column: 'in_progress', movedAt: new Date().toISOString() } }, lastPruned: '' };
  assert.equal(resolveColumn(card, overlay), 'done');
});

test('unchecked card with in_progress overlay entry resolves to in_progress', () => {
  const card = { key: 'ghi', text: 'x', checked: false, doneMarker: false };
  const overlay = { overlay: { ghi: { column: 'in_progress', movedAt: new Date().toISOString() } }, lastPruned: '' };
  assert.equal(resolveColumn(card, overlay), 'in_progress');
});

test('unchecked card with no overlay entry resolves to backlog', () => {
  const card = { key: 'jkl', text: 'x', checked: false, doneMarker: false };
  assert.equal(resolveColumn(card, emptyOverlay), 'backlog');
});

// ── pruneOverlay ──────────────────────────────────────────────────────────────

test('orphaned key older than 30 days is removed', () => {
  const movedAt = new Date(Date.now() - 31 * 24 * 60 * 60 * 1000).toISOString();
  const overlay = {
    overlay: { orphan: { column: 'in_progress', movedAt } },
    lastPruned: '',
  };
  const liveKeys = new Set(); // orphan not in live keys
  const result = pruneOverlay(overlay, liveKeys, new Date());
  assert.equal(Object.keys(result.overlay).length, 0);
  assert.ok(result.lastPruned); // timestamp updated
});

test('key still in live boards is not pruned even if old', () => {
  const movedAt = new Date(Date.now() - 31 * 24 * 60 * 60 * 1000).toISOString();
  const overlay = {
    overlay: { livekey: { column: 'in_progress', movedAt } },
    lastPruned: '',
  };
  const liveKeys = new Set(['livekey']);
  const result = pruneOverlay(overlay, liveKeys, new Date());
  assert.ok(result.overlay['livekey']);
});

test('key less than 30 days old is not pruned even when orphaned', () => {
  const movedAt = new Date(Date.now() - 10 * 24 * 60 * 60 * 1000).toISOString();
  const overlay = {
    overlay: { neworphan: { column: 'in_progress', movedAt } },
    lastPruned: '',
  };
  const liveKeys = new Set();
  const result = pruneOverlay(overlay, liveKeys, new Date());
  assert.ok(result.overlay['neworphan']);
});

// ── loadOverlay / saveOverlay ─────────────────────────────────────────────────

test('loadOverlay returns empty overlay when file does not exist', async () => {
  const tmpFile = path.join(os.tmpdir(), `kanban_test_${Date.now()}.json`);
  const result = await loadOverlay(tmpFile);
  assert.deepEqual(result.overlay, {});
  assert.ok(result.lastPruned);
});

test('saveOverlay writes valid JSON and loadOverlay reads it back', async () => {
  const tmpFile = path.join(os.tmpdir(), `kanban_test_${Date.now()}.json`);
  const data = {
    overlay: { abc123: { column: 'in_progress', movedAt: '2026-07-12T10:00:00Z' } },
    lastPruned: '2026-07-12T00:00:00Z',
  };
  await saveOverlay(tmpFile, data);
  const read = await loadOverlay(tmpFile);
  assert.deepEqual(read, data);
  await fsp.unlink(tmpFile).catch(() => {});
});

test('saveOverlay is atomic (temp-then-rename does not leave partial files)', async () => {
  // Verify that the file can be safely read immediately after a write completes.
  // We can't easily simulate a crash, but we confirm the rename-based approach
  // produces a fully-readable file (not empty or partially written JSON).
  const tmpFile = path.join(os.tmpdir(), `kanban_atomic_${Date.now()}.json`);
  const data = { overlay: { k: { column: 'backlog', movedAt: '2026-07-12T00:00:00Z' } }, lastPruned: '2026-07-12T00:00:00Z' };
  await saveOverlay(tmpFile, data);
  const raw = await fsp.readFile(tmpFile, 'utf8');
  // Must parse without throwing
  const parsed = JSON.parse(raw);
  assert.equal(parsed.overlay.k.column, 'backlog');
  await fsp.unlink(tmpFile).catch(() => {});
});
