// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import { boltPath, taskState } from '../../src/components/streamnet/traceBolts.ts';
import { pipelineLayout } from '../../src/components/streamnet/pipelineLayout.ts';
import type { StreamNetResponse, PipelineResponse } from '../../src/components/streamnet/streamNetData.ts';
import {
  advanceElapsed,
  phaseOf,
  HEARTBEAT_MS,
} from '../../src/components/streamnet/useHeartbeat.ts';

const streamnet = {
  inputs: [], outputs: [],
  agents: [
    { id: 'engineering.orion', name: 'Orion', stream: 'chinook_brief', division: 'engineering' },
    { id: 'devops.network_coordinator', name: 'Ren', stream: 'platform', division: 'devops' },
    { id: 'devops.sentinel', name: 'Sentinel', stream: 'platform', division: 'devops' },
  ],
  edges: [],
  crm: null, traffic: null, gates: null, rules: null, freshness: null,
} as unknown as StreamNetResponse;

const pipeline: PipelineResponse = {
  today: '2026-09-03',
  stages: [
    { id: 'feeds', label: 'Feeds', agents: [], ok: true, at: null, count: 8, detail: null },
    { id: 'ren', label: 'Ren', agents: ['devops.network_coordinator'], ok: true, at: null, count: 1, detail: null },
    { id: 'orion', label: 'Orion', agents: ['engineering.orion'], ok: true, at: null, count: 3, detail: null },
    { id: 'editor', label: 'Editor', agents: [], ok: true, at: null, count: 2, detail: null },
    { id: 'brief', label: 'Brief', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'approve', label: 'Approve', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'publish', label: 'Publish', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'views', label: 'Views', agents: [], ok: false, at: null, count: 0, detail: null },
    { id: 'revenue', label: 'Revenue', agents: [], ok: false, at: null, count: 0, detail: null },
  ],
  days: [],
};

const layout = pipelineLayout(streamnet, pipeline);

test('boltPath returns prev-stage → agent → next-stage for a docked agent', () => {
  const path = boltPath('engineering.orion', 'orion', layout);
  assert.ok(path);
  const [prev, agent, next] = path!;
  assert.deepEqual(prev, layout.stages.find((s) => s.id === 'ren')!.pos);
  assert.deepEqual(agent, layout.agents.find((a) => a.id === 'engineering.orion')!.pos);
  assert.deepEqual(next, layout.stages.find((s) => s.id === 'editor')!.pos);
  // runs left→right along the spine
  assert.ok(prev[0] < agent[0] && agent[0] <= next[0]);
});

test('boltPath clamps at the spine ends instead of going out of range', () => {
  // 'feeds' is the first stage — there is no stage before it, so `from`
  // clamps to 'feeds' itself rather than throwing/underflowing.
  const path = boltPath('devops.network_coordinator', 'feeds', layout);
  assert.ok(path);
  assert.deepEqual(path![0], layout.stages[0].pos);
});

test('boltPath returns null for an unplaced agent or unknown stage', () => {
  assert.equal(boltPath('nope.agent', 'orion', layout), null);
  assert.equal(boltPath('engineering.orion', 'no_such_stage', layout), null);
});

test('taskState maps log kinds to token states', () => {
  assert.equal(taskState('alert'), 'error');
  assert.equal(taskState('trigger'), 'sensing');
  assert.equal(taskState('pass'), 'acting');
  assert.equal(taskState('job'), 'acting');
});

test('heartbeat phase is monotonic within a beat and clamps at 1', () => {
  let elapsed = 0;
  let prev = phaseOf(elapsed);
  for (let i = 0; i < 400; i++) {           // ~6.6s of 60fps frames
    elapsed = advanceElapsed(elapsed, 16.7);
    const p = phaseOf(elapsed);
    assert.ok(p >= prev, `phase went backwards at frame ${i}`);
    assert.ok(p >= 0 && p <= 1);
    prev = p;
  }
  assert.equal(prev, 1);                    // late beat parks at full phase
});

test('heartbeat phase resets to 0 when the next beat arrives', () => {
  let elapsed = advanceElapsed(0, HEARTBEAT_MS / 2);
  assert.ok(Math.abs(phaseOf(elapsed) - 0.5) < 1e-9);
  elapsed = 0;                              // what the tick-change effect does
  assert.equal(phaseOf(elapsed), 0);
  assert.ok(phaseOf(advanceElapsed(elapsed, 16.7)) > 0);
});

test('advanceElapsed ignores a negative delta', () => {
  assert.equal(advanceElapsed(100, -50), 100);
});
