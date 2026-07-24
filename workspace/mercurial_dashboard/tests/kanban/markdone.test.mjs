import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { markTaskDone, taskKey } from '../../server/kanban.mjs';

async function makeTmpOsRoot() {
  const root = await fsp.mkdtemp(path.join(os.tmpdir(), 'kanban_done_'));
  await fsp.mkdir(path.join(root, 'docs'), { recursive: true });
  await fsp.writeFile(path.join(root, 'docs', 'TODO.md'),
    `## P1\n\n- [ ] Global task one\n- [x] Already done\n`);
  await fsp.mkdir(path.join(root, 'workspace', 'alpha'), { recursive: true });
  await fsp.writeFile(path.join(root, 'workspace', 'alpha', 'TODO.md'),
    `- [ ] Alpha task one\n  - [ ] sub item\n- [ ] Alpha task two\n`);
  return root;
}

test('markTaskDone flips the matching checkbox on the global board', async () => {
  const root = await makeTmpOsRoot();
  const key  = taskKey('global', 'Global task one');
  const text = await markTaskDone(root, 'global', key);
  assert.equal(text, 'Global task one');
  const md = await fsp.readFile(path.join(root, 'docs', 'TODO.md'), 'utf8');
  assert.match(md, /- \[x\] Global task one/);
  assert.match(md, /- \[x\] Already done/); // untouched
});

test('markTaskDone flips only the matching line on a project board', async () => {
  const root = await makeTmpOsRoot();
  const key  = taskKey('alpha', 'Alpha task two');
  await markTaskDone(root, 'alpha', key);
  const md = await fsp.readFile(path.join(root, 'workspace', 'alpha', 'TODO.md'), 'utf8');
  assert.match(md, /- \[ \] Alpha task one/);
  assert.match(md, /- \[ \] sub item/);
  assert.match(md, /- \[x\] Alpha task two/);
});

test('markTaskDone throws 404 for unknown key', async () => {
  const root = await makeTmpOsRoot();
  await assert.rejects(
    () => markTaskDone(root, 'global', taskKey('global', 'No such task')),
    (err) => err.status === 404,
  );
});

test('markTaskDone rejects a path-traversal boardId with 400, never touches the filesystem outside osRoot', async () => {
  const root = await makeTmpOsRoot();
  await assert.rejects(
    () => markTaskDone(root, '../../etc', taskKey('alpha', 'Alpha task two')),
    (err) => err.status === 400,
  );
});
