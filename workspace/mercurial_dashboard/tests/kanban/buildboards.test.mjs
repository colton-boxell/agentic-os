import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { buildBoards, taskKey } from '../../server/kanban.mjs';

async function makeTmpOsRoot() {
  const root = await fsp.mkdtemp(path.join(os.tmpdir(), 'kanban_os_'));
  // docs/TODO.md (global board)
  await fsp.mkdir(path.join(root, 'docs'), { recursive: true });
  await fsp.writeFile(path.join(root, 'docs', 'TODO.md'), `## P1

- [ ] Global task one
- [x] Global task two done

## P2

- [ ] Global task three
`);
  // workspace/alpha/TODO.md
  await fsp.mkdir(path.join(root, 'workspace', 'alpha'), { recursive: true });
  await fsp.writeFile(path.join(root, 'workspace', 'alpha', 'TODO.md'), `- [ ] Alpha task one\n- [ ] Alpha task two\n`);

  // workspace/beta/TODO.md (second project)
  await fsp.mkdir(path.join(root, 'workspace', 'beta'), { recursive: true });
  await fsp.writeFile(path.join(root, 'workspace', 'beta', 'TODO.md'), `- [ ] Beta task *(DONE 2026-07-10)*\n`);

  // workspace/scripts (should be excluded by SCAN_EXCLUDE)
  await fsp.mkdir(path.join(root, 'workspace', 'scripts'), { recursive: true });
  await fsp.writeFile(path.join(root, 'workspace', 'scripts', 'TODO.md'), `- [ ] Should not appear\n`);

  // workspace/nodeps (no TODO.md — should not appear)
  await fsp.mkdir(path.join(root, 'workspace', 'nodeps'), { recursive: true });

  return root;
}

test('buildBoards returns global board first, then projects alphabetically', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  assert.equal(boards[0].id, 'global');
  assert.equal(boards[0].label, 'Portfolio');

  const ids = boards.slice(1).map(b => b.id);
  assert.deepEqual(ids, [...ids].sort(), 'project boards not sorted alphabetically');

  await fsp.rm(root, { recursive: true, force: true });
});

test('buildBoards excludes SCAN_EXCLUDE directories', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  const ids = boards.map(b => b.id);
  assert.ok(!ids.includes('scripts'), 'scripts should be excluded');

  await fsp.rm(root, { recursive: true, force: true });
});

test('buildBoards skips workspace dirs without TODO.md', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  const ids = boards.map(b => b.id);
  assert.ok(!ids.includes('nodeps'), 'nodeps has no TODO.md and should not appear');

  await fsp.rm(root, { recursive: true, force: true });
});

test('cards in boards have the correct column field', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  const global = boards.find(b => b.id === 'global');
  const doneCard = global.cards.find(c => c.text === 'Global task two done');
  assert.equal(doneCard?.column, 'done');

  const backlogCard = global.cards.find(c => c.text === 'Global task one');
  assert.equal(backlogCard?.column, 'backlog');

  await fsp.rm(root, { recursive: true, force: true });
});

test('doneMarker card appears in done column', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const boards = await buildBoards(root, overlayPath);

  const beta = boards.find(b => b.id === 'beta');
  assert.ok(beta, 'beta board not found');
  assert.equal(beta.cards[0].column, 'done');
  assert.equal(beta.cards[0].text, 'Beta task');

  await fsp.rm(root, { recursive: true, force: true });
});

test('buildBoards prunes and updates the overlay file', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');

  // Pre-seed an orphaned entry older than 30 days
  const oldDate = new Date(Date.now() - 31 * 24 * 60 * 60 * 1000).toISOString();
  await fsp.writeFile(overlayPath, JSON.stringify({
    overlay: { orphankey: { column: 'in_progress', movedAt: oldDate } },
    lastPruned: oldDate,
  }));

  await buildBoards(root, overlayPath);

  const written = JSON.parse(await fsp.readFile(overlayPath, 'utf8'));
  assert.equal(Object.keys(written.overlay).length, 0, 'orphaned key should have been pruned');

  await fsp.rm(root, { recursive: true, force: true });
});

test('overlay in_progress entry drives card column through buildBoards', async () => {
  const root = await makeTmpOsRoot();
  const overlayPath = path.join(root, 'kanban_state.json');
  const key = taskKey('global', 'Global task one');
  await fsp.writeFile(overlayPath, JSON.stringify({
    overlay: { [key]: { column: 'in_progress', movedAt: new Date().toISOString() } },
    lastPruned: new Date().toISOString(),
  }));

  const boards = await buildBoards(root, overlayPath);
  const global = boards.find(b => b.id === 'global');
  const card = global.cards.find(c => c.text === 'Global task one');
  assert.equal(card?.column, 'in_progress');

  await fsp.rm(root, { recursive: true, force: true });
});
