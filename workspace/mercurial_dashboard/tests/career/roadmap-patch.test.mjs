import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { patchMilestoneStatus } from '../../server/career.mjs';

const SAMPLE_YAML = `milestones:
  - id: network_plus
    name: CompTIA Network+ (N10-009)
    phase: apprentice
    status: in_progress
    target: 2026-09-30
    actions:
      - "Weekly drills"
    notes: "~$350 exam"

  - id: red_seal_309a
    name: Red Seal IP exam
    phase: red_seal_prep
    status: pending
    notes: ""
`;

async function makeFixture() {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'career_test_'));
  const roadmapPath = path.join(dir, 'ROADMAP.yaml');
  const completionsPath = path.join(dir, 'completions.jsonl');
  const flagPath = path.join(dir, 'milestone_completed.json');
  await fsp.writeFile(roadmapPath, SAMPLE_YAML, 'utf8');
  return { dir, roadmapPath, completionsPath, flagPath };
}

test('updates status in ROADMAP.yaml preserving other content', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const raw = await fsp.readFile(roadmapPath, 'utf8');
  assert.ok(raw.includes('status: done'), 'status should be updated to done');
  assert.ok(raw.includes('name: CompTIA Network+ (N10-009)'), 'name should be preserved');
  assert.ok(raw.includes('notes: "~$350 exam"'), 'notes should be preserved');
  assert.ok(raw.includes('status: pending'), 'other milestone status should be unchanged');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('appends a line to completions.jsonl', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const log = await fsp.readFile(completionsPath, 'utf8');
  const entry = JSON.parse(log.trim());
  assert.equal(entry.id, 'network_plus');
  assert.equal(entry.status, 'done');
  assert.equal(entry.prev, 'in_progress');
  assert.ok(typeof entry.at === 'string');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('writes flag file when status becomes done', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  const flag = JSON.parse(await fsp.readFile(flagPath, 'utf8'));
  assert.equal(flag.id, 'network_plus');
  assert.equal(flag.name, 'CompTIA Network+ (N10-009)');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('deletes flag file when reverting from done', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  // First mark done
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'done');
  // Then revert
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'in_progress');
  const flagExists = await fsp.access(flagPath).then(() => true).catch(() => false);
  assert.equal(flagExists, false, 'flag should be deleted on revert');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('throws 404 for unknown milestone id', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await assert.rejects(
    () => patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'nonexistent', 'done'),
    (err) => { assert.equal(err.status, 404); return true; }
  );
  await fsp.rm(dir, { recursive: true, force: true });
});

test('throws 400 for invalid status value', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await assert.rejects(
    () => patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'invalid'),
    (err) => { assert.equal(err.status, 400); return true; }
  );
  await fsp.rm(dir, { recursive: true, force: true });
});

test('no-op when status is unchanged', async () => {
  const { dir, roadmapPath, completionsPath, flagPath } = await makeFixture();
  await patchMilestoneStatus(roadmapPath, completionsPath, flagPath, 'network_plus', 'in_progress');
  const logExists = await fsp.access(completionsPath).then(() => true).catch(() => false);
  assert.equal(logExists, false, 'completions log should not be written on no-op');
  await fsp.rm(dir, { recursive: true, force: true });
});
