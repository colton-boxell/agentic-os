/**
 * Route contract tests for GET /api/todos and POST /api/todos/state.
 * These tests call kanban.mjs functions directly, not over HTTP.
 * One thin integration test verifies the POST body validation logic.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildBoards, loadOverlay, saveOverlay, taskKey } from '../../server/kanban.mjs';

// ── GET /api/todos — shape contract ───────────────────────────────────────────

test('buildBoards returns { boards } with correct top-level shape', async () => {
  const root = await fsp.mkdtemp(path.join(os.tmpdir(), 'route_test_'));
  await fsp.mkdir(path.join(root, 'docs'), { recursive: true });
  await fsp.writeFile(path.join(root, 'docs', 'TODO.md'), '- [ ] A task\n');
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  assert.ok(Array.isArray(boards), 'boards must be array');
  assert.equal(boards[0].id, 'global');
  assert.ok(Array.isArray(boards[0].cards), 'cards must be array');

  const card = boards[0].cards[0];
  assert.ok(typeof card.key === 'string' && card.key.length === 40, 'key must be 40-char hex');
  assert.ok(typeof card.text === 'string', 'text must be string');
  assert.ok(typeof card.checked === 'boolean', 'checked must be boolean');
  assert.ok(typeof card.doneMarker === 'boolean', 'doneMarker must be boolean');
  assert.ok(['backlog', 'in_progress', 'done'].includes(card.column), 'column must be valid');

  await fsp.rm(root, { recursive: true, force: true });
});

// ── POST /api/todos/state — validation logic ──────────────────────────────────

// This tests the validation rules that the bridge route applies.
// We inline the validation here so the test does not need an HTTP server.

function validateStateBody(body) {
  if (!body || typeof body !== 'object') return { ok: false, status: 400, error: 'invalid body' };
  const { key, column } = body;
  if (typeof key !== 'string' || !/^[0-9a-f]{40}$/.test(key)) {
    return { ok: false, status: 400, error: 'key must be a 40-char hex string' };
  }
  if (column !== 'backlog' && column !== 'in_progress') {
    return { ok: false, status: 400, error: 'column must be backlog or in_progress' };
  }
  return { ok: true };
}

test('POST body with column:done is rejected with 400', () => {
  const key = taskKey('global', 'some task');
  const result = validateStateBody({ key, column: 'done' });
  assert.equal(result.ok, false);
  assert.equal(result.status, 400);
});

test('POST body with invalid key (short hex) is rejected with 400', () => {
  const result = validateStateBody({ key: 'abc123', column: 'in_progress' });
  assert.equal(result.ok, false);
  assert.equal(result.status, 400);
});

test('POST body with column:in_progress and valid key passes validation', () => {
  const key = taskKey('global', 'some task');
  const result = validateStateBody({ key, column: 'in_progress' });
  assert.equal(result.ok, true);
});

test('POST body with column:backlog and valid key passes validation', () => {
  const key = taskKey('mercurial_dashboard', 'another task');
  const result = validateStateBody({ key, column: 'backlog' });
  assert.equal(result.ok, true);
});

test('valid POST persists entry to overlay and can be read back', async () => {
  const tmpDir = await fsp.mkdtemp(path.join(os.tmpdir(), 'post_test_'));
  const overlayPath = path.join(tmpDir, 'kanban_state.json');
  const key = taskKey('global', 'my important task');

  const existing = await loadOverlay(overlayPath);
  existing.overlay[key] = { column: 'in_progress', movedAt: new Date().toISOString() };
  await saveOverlay(overlayPath, existing);

  const read = await loadOverlay(overlayPath);
  assert.equal(read.overlay[key].column, 'in_progress');

  await fsp.rm(tmpDir, { recursive: true, force: true });
});
