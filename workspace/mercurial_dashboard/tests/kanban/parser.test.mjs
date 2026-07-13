import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseTodoMarkdown, taskKey } from '../../server/kanban.mjs';

// ── taskKey ───────────────────────────────────────────────────────────────────

test('taskKey returns 40-char hex string', () => {
  const k = taskKey('global', 'Red Seal exam engine');
  assert.equal(k.length, 40);
  assert.match(k, /^[0-9a-f]+$/);
});

test('taskKey is stable across calls', () => {
  assert.equal(taskKey('global', 'foo'), taskKey('global', 'foo'));
});

test('taskKey differs by boardId', () => {
  assert.notEqual(taskKey('global', 'foo'), taskKey('mercurial_dashboard', 'foo'));
});

// ── parseTodoMarkdown ─────────────────────────────────────────────────────────

const SAMPLE = `
## P1 — Build next

- [ ] Red Seal exam engine — first bank shipped
  - [ ] 309A questions
  - [x] scoring module
- [x] Sales division pipeline verified

## P2 — Planned

- [ ] Trading stat-arb cleanup *(DONE 2026-07-10)*
Plain prose line should be ignored
`;

test('parses top-level unchecked checkbox as card with checked:false', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const card = cards.find(c => c.text === 'Red Seal exam engine — first bank shipped');
  assert.ok(card, 'card not found');
  assert.equal(card.checked, false);
  assert.equal(card.doneMarker, false);
});

test('parses top-level checked checkbox as card with checked:true', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const card = cards.find(c => c.text === 'Sales division pipeline verified');
  assert.ok(card, 'card not found');
  assert.equal(card.checked, true);
});

test('nested checkboxes are counted as subItems, not independent cards', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const card = cards.find(c => c.text === 'Red Seal exam engine — first bank shipped');
  assert.ok(card, 'parent card not found');
  assert.deepEqual(card.subItems, { total: 2, done: 1 });
  // nested items must NOT appear as top-level cards
  const nested = cards.find(c => c.text === '309A questions');
  assert.equal(nested, undefined);
});

test('*(DONE ...)* marker sets doneMarker:true regardless of checkbox state', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const card = cards.find(c => c.text === 'Trading stat-arb cleanup');
  assert.ok(card, 'card not found');
  assert.equal(card.doneMarker, true);
  // text must have the marker stripped
  assert.ok(!card.text.includes('*(DONE'), `text still contains marker: ${card.text}`);
});

test('section headings become tag for subsequent cards', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const card = cards.find(c => c.text === 'Red Seal exam engine — first bank shipped');
  assert.equal(card?.tag, 'P1 — Build next');
  const p2card = cards.find(c => c.text === 'Trading stat-arb cleanup');
  assert.equal(p2card?.tag, 'P2 — Planned');
});

test('non-checkbox prose lines are ignored', () => {
  const cards = parseTodoMarkdown(SAMPLE, 'global');
  const plain = cards.find(c => c.text === 'Plain prose line should be ignored');
  assert.equal(plain, undefined);
});

test('AUTONOMY CHECKLIST section is skipped entirely', () => {
  const md = `
## AUTONOMY CHECKLIST

✓ web research allowed
✗ live trades blocked

- [ ] Real card after checklist
`;
  const cards = parseTodoMarkdown(md, 'proj');
  assert.equal(cards.length, 1);
  assert.equal(cards[0].text, 'Real card after checklist');
});

test('card with no subItems has no subItems property', () => {
  const md = '- [ ] Simple task\n';
  const cards = parseTodoMarkdown(md, 'global');
  assert.equal(cards[0].subItems, undefined);
});

test('card key matches taskKey(boardId, text)', () => {
  const md = '- [ ] My task\n';
  const cards = parseTodoMarkdown(md, 'proj');
  assert.equal(cards[0].key, taskKey('proj', 'My task'));
});
