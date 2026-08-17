import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {
  insertAgentIntakeLine,
  listProposals,
  decideProposal,
} from '../../server/proposals.mjs';
import { taskKey } from '../../server/kanban.mjs';

// ── insertAgentIntakeLine ───────────────────────────────────────────────────

test('insertAgentIntakeLine creates the block when absent', () => {
  const md = '## P1\n\n- [ ] existing task\n';
  const out = insertAgentIntakeLine(md, '- [ ] new proposed task');
  assert.match(out, /- \[ \] existing task/);
  assert.match(out, /<!-- human-locked -->\n<!-- agentic-os:agent-intake -->\n- \[ \] new proposed task\n<!-- \/human-locked -->/);
});

test('insertAgentIntakeLine appends into an existing block, preserving other lines', () => {
  const md = [
    '## P1',
    '',
    '<!-- human-locked -->',
    '<!-- agentic-os:agent-intake -->',
    '- [ ] first proposed task',
    '<!-- /human-locked -->',
    '',
  ].join('\n');
  const out = insertAgentIntakeLine(md, '- [ ] second proposed task');
  assert.match(out, /- \[ \] first proposed task/);
  assert.match(out, /- \[ \] second proposed task/);
  // second line lands before the closing sentinel
  const closeIdx = out.indexOf('<!-- /human-locked -->');
  const secondIdx = out.indexOf('- [ ] second proposed task');
  assert.ok(secondIdx < closeIdx);
});

test('insertAgentIntakeLine throws if the block is missing its closing sentinel', () => {
  const md = '<!-- human-locked -->\n<!-- agentic-os:agent-intake -->\n- [ ] orphaned\n';
  assert.throws(() => insertAgentIntakeLine(md, '- [ ] x'));
});

test('insertAgentIntakeLine ignores an unrelated human-locked block and creates its own', () => {
  const md = [
    '<!-- human-locked -->',
    '- [ ] a human wrote this by hand',
    '<!-- /human-locked -->',
    '',
  ].join('\n');
  const out = insertAgentIntakeLine(md, '- [ ] agent proposed task');
  // Original human block untouched
  assert.match(out, /- \[ \] a human wrote this by hand/);
  // A second, distinct locked block was created for the agent-intake marker
  const blockCount = (out.match(/<!-- human-locked -->/g) || []).length;
  assert.equal(blockCount, 2);
  assert.match(out, /<!-- agentic-os:agent-intake -->\n- \[ \] agent proposed task/);
});

// ── listProposals ────────────────────────────────────────────────────────────

async function writeInboxMsg(inboxDir, msg) {
  await fsp.mkdir(inboxDir, { recursive: true });
  await fsp.writeFile(path.join(inboxDir, `${msg.id}.json`), JSON.stringify(msg));
}

test('listProposals returns only task_proposal messages, ignores others', async () => {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_list_'));
  const inbox = path.join(tmp, 'inbox');
  await writeInboxMsg(inbox, {
    id: 'p1', from: 'executive.orchestrator', to: 'board', subject: 'Do X', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  await writeInboxMsg(inbox, {
    id: 'm1', from: 'executive.orchestrator', to: 'board', subject: 'Just a memo', body: '',
    thread: null, type: 'memo', ts: '2026-07-23T10:00:01-06:00',
  });
  const proposals = await listProposals(inbox);
  assert.equal(proposals.length, 1);
  assert.equal(proposals[0].id, 'p1');
  assert.equal(proposals[0].project, 'contracting');
});

test('listProposals ignores malformed JSON and non-.json files without throwing', async () => {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_bad_'));
  const inbox = path.join(tmp, 'inbox');
  await fsp.mkdir(inbox, { recursive: true });
  await fsp.writeFile(path.join(inbox, 'broken.json'), '{not json');
  await fsp.writeFile(path.join(inbox, 'readme.txt'), 'not a message');
  const proposals = await listProposals(inbox);
  assert.deepEqual(proposals, []);
});

test('listProposals returns empty array when inbox dir does not exist', async () => {
  const proposals = await listProposals('/nonexistent/path/inbox');
  assert.deepEqual(proposals, []);
});

// ── decideProposal ───────────────────────────────────────────────────────────

async function makeTmpBusAndProject() {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_decide_'));
  const inbox = path.join(tmp, 'bus', 'board', 'inbox');
  const processed = path.join(tmp, 'bus', 'board', 'processed');
  await fsp.mkdir(inbox, { recursive: true });
  await fsp.mkdir(path.join(tmp, 'workspace', 'contracting'), { recursive: true });
  await fsp.writeFile(
    path.join(tmp, 'workspace', 'contracting', 'TODO.md'),
    '## P1\n\n- [ ] existing task\n',
  );
  return { osRoot: tmp, inbox, processed };
}

test('decideProposal reject moves the file and writes nothing', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'rej1', from: 'executive.orchestrator', to: 'board', subject: 'Reject me', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'rej1', 'reject');
  assert.equal(result.written, false);
  assert.deepEqual(await fsp.readdir(inbox), []);
  assert.deepEqual(await fsp.readdir(processed), ['rej1.json']);
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.doesNotMatch(todo, /Reject me/);
});

test('decideProposal approve writes the intake block and moves the file', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'app1', from: 'executive.orchestrator', to: 'board', subject: 'Approve me', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'app1', 'approve');
  assert.equal(result.written, true);
  assert.equal(result.project, 'contracting');
  assert.equal(result.from, 'executive.orchestrator');
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.match(todo, /- \[ \] Approve me \*\(from system\.vera, 2026-07-23\)\*/);
  assert.match(todo, /<!-- human-locked -->/);
  assert.match(todo, /<!-- agentic-os:agent-intake -->/);
  assert.deepEqual(await fsp.readdir(processed), ['app1.json']);
});

test('decideProposal approving two proposals for the same project appends into one shared block', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'app2a', from: 'executive.orchestrator', to: 'board', subject: 'First task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  await decideProposal(osRoot, inbox, processed, 'app2a', 'approve');
  await writeInboxMsg(inbox, {
    id: 'app2b', from: 'executive.orchestrator', to: 'board', subject: 'Second task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:01-06:00',
  });
  await decideProposal(osRoot, inbox, processed, 'app2b', 'approve');
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.match(todo, /First task/);
  assert.match(todo, /Second task/);
  const openCount = (todo.match(/<!-- human-locked -->/g) || []).length;
  const closeCount = (todo.match(/<!-- \/human-locked -->/g) || []).length;
  assert.equal(openCount, 1, 'expected exactly one shared locked block');
  assert.equal(closeCount, 1);
});

test('decideProposal approving a duplicate subject twice is caught by the dedup guard', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'dup2a', from: 'executive.orchestrator', to: 'board', subject: 'Duplicate task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const first = await decideProposal(osRoot, inbox, processed, 'dup2a', 'approve');
  assert.equal(first.written, true);
  await writeInboxMsg(inbox, {
    id: 'dup2b', from: 'executive.orchestrator', to: 'board', subject: 'Duplicate task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:05:00-06:00',
  });
  const second = await decideProposal(osRoot, inbox, processed, 'dup2b', 'approve');
  assert.equal(second.written, false);
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  const occurrences = (todo.match(/Duplicate task/g) || []).length;
  assert.equal(occurrences, 1, 'expected the duplicate task line to appear exactly once');
});

test('decideProposal approve skips the write but still processes when the task already exists', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  const key = taskKey('contracting', 'existing task');
  await writeInboxMsg(inbox, {
    id: 'dup1', from: 'executive.orchestrator', to: 'board', subject: 'existing task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'dup1', 'approve');
  assert.equal(result.written, false);
  assert.ok(key, 'sanity: taskKey computed');
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.doesNotMatch(todo, /agent-intake/);
  assert.deepEqual(await fsp.readdir(processed), ['dup1.json']);
});

test('decideProposal approve rejects project: "global" with status 400', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'glob1', from: 'executive.orchestrator', to: 'board', subject: 'Global task', body: '',
    thread: null, type: 'task_proposal', project: 'global', ts: '2026-07-23T10:00:00-06:00',
  });
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'glob1', 'approve'),
    (err) => err.status === 400,
  );
});

test('decideProposal approve rejects a project with no TODO.md with status 400', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'nop1', from: 'executive.orchestrator', to: 'board', subject: 'No project', body: '',
    thread: null, type: 'task_proposal', project: 'no_such_project', ts: '2026-07-23T10:00:00-06:00',
  });
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'nop1', 'approve'),
    (err) => err.status === 400,
  );
});

test('decideProposal on unknown id throws 404', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'nonexistent-id', 'approve'),
    (err) => err.status === 404,
  );
});

test('decideProposal approve rejects a path-traversal project id with 400, never escapes osRoot', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'trav1', from: 'executive.orchestrator', to: 'board', subject: 'Escape attempt', body: '',
    thread: null, type: 'task_proposal', project: '../../etc', ts: '2026-07-23T10:00:00-06:00',
  });
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'trav1', 'approve'),
    (err) => err.status === 400,
  );
});
