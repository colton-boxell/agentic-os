// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import { boltPath, taskState } from '../../src/components/streamnet/traceBolts.ts';
import { layeredLayout } from '../../src/components/streamnet/layeredLayout.ts';
import type { StreamNetResponse } from '../../src/components/streamnet/streamNetData.ts';
import {
  advanceElapsed,
  phaseOf,
  HEARTBEAT_MS,
} from '../../src/components/streamnet/useHeartbeat.ts';

const payload = {
  inputs: [{ id: 'chinook_brief', net: 10 }, { id: 'consulting', net: 0 }],
  outputs: [{ id: 'chinook_brief', net: 10 }, { id: 'consulting', net: 0 }],
  agents: [
    { id: 'chinook.editor', name: 'Editor', stream: 'chinook_brief' },
    { id: 'sales.rep', name: 'Rep', stream: 'consulting' },
  ],
  edges: [],
  crm: null, traffic: null, gates: null, rules: null, freshness: null,
} as unknown as StreamNetResponse;

const layout = layeredLayout(payload);

test('boltPath returns input → agent → output for the agent stream', () => {
  const path = boltPath('chinook.editor', 'chinook_brief', layout);
  assert.ok(path);
  assert.equal(path!.length, 3);
  const [input, agent, output] = path!;
  assert.deepEqual(input, layout.inputs.find((n) => n.id === 'chinook_brief')!.pos);
  assert.deepEqual(agent, layout.agents.find((n) => n.id === 'chinook.editor')!.pos);
  assert.deepEqual(output, layout.outputs.find((n) => n.id === 'chinook_brief')!.pos);
  // runs left→right through all three columns
  assert.ok(input[0] < agent[0] && agent[0] < output[0]);
});

test('boltPath picks the OTHER stream for the other agent', () => {
  const path = boltPath('sales.rep', 'consulting', layout)!;
  assert.deepEqual(path[0], layout.inputs.find((n) => n.id === 'consulting')!.pos);
  assert.deepEqual(path[2], layout.outputs.find((n) => n.id === 'consulting')!.pos);
});

test('boltPath returns null for an unplaced agent or unknown stream', () => {
  assert.equal(boltPath('nope.agent', 'chinook_brief', layout), null);
  assert.equal(boltPath('chinook.editor', 'no_such_stream', layout), null);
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
