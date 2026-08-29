// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  layeredLayout,
  streamOrder,
  INPUT_X,
  OUTPUT_X,
  AGENT_X_SPAN,
} from '../../src/components/streamnet/layeredLayout.ts';
import type { StreamNetResponse } from '../../src/components/streamnet/streamNetData.ts';

const payload = (): StreamNetResponse => ({
  inputs: [
    { id: 'website_leads', net: 12, active: true },
    { id: 'gym_management', net: 0, active: true },
    { id: 'products', net: null, active: false },
    { id: 'platform', net: -3, active: true },
  ],
  outputs: [
    { id: 'website_leads', net: 12 },
    { id: 'gym_management', net: 0 },
    { id: 'products', net: null },
  ],
  agents: [
    { id: 'a.one', name: 'One', stream: 'website_leads' },
    { id: 'a.two', name: 'Two', stream: 'website_leads' },
    { id: 'b.one', name: 'B One', stream: 'platform' },
    { id: 'c.one', name: 'C One', stream: 'gym_management' },
    { id: 'z.odd', name: 'Odd', stream: 'unlisted_stream' },
  ],
  edges: [
    { from: 'a.one', to: 'b.one', count: 4 },
    { from: 'a.two', to: 'c.one', count: 1 },
    { from: 'a.one', to: 'ghost.agent', count: 9 },
  ],
  crm: {}, traffic: {}, gates: null, rules: [], freshness: [],
});

test('inputs and outputs land in their fixed x-columns', () => {
  const { inputs, outputs } = layeredLayout(payload());
  assert.equal(inputs.length, 4);
  assert.equal(outputs.length, 3);
  for (const n of inputs) assert.equal(n.pos[0], INPUT_X);
  for (const n of outputs) assert.equal(n.pos[0], OUTPUT_X);
});

test("each agent's x matches its stream sub-column, inside the agent span", () => {
  const data = payload();
  const { agents } = layeredLayout(data);
  const order = streamOrder(data.inputs, data.agents);
  const xFor = (col: number) => (col / (order.length - 1) - 0.5) * AGENT_X_SPAN;

  assert.equal(agents.length, data.agents.length);
  for (const laid of agents) {
    const src = data.agents.find((a) => a.id === laid.id)!;
    assert.equal(laid.pos[0], xFor(order.indexOf(src.stream)), `${laid.id} (${src.stream})`);
    assert.ok(Math.abs(laid.pos[0]) <= AGENT_X_SPAN / 2);
  }
  // Stream order follows the payload's inputs; unknown streams append.
  assert.deepEqual(order, ['website_leads', 'gym_management', 'products', 'platform', 'unlisted_stream']);
  // Same-stream agents share a column and differ on y.
  const ws = agents.filter((a) => a.id.startsWith('a.'));
  assert.equal(ws[0].pos[0], ws[1].pos[0]);
  assert.notEqual(ws[0].pos[1], ws[1].pos[1]);
});

test('edges are filtered to placed agents', () => {
  const { edges } = layeredLayout(payload());
  assert.deepEqual(edges.map((e) => `${e.from}->${e.to}`), ['a.one->b.one', 'a.two->c.one']);
});

test('layout is deterministic across calls', () => {
  assert.deepEqual(layeredLayout(payload()), layeredLayout(payload()));
});

test('z jitter breaks coplanarity without moving x/y', () => {
  const { inputs } = layeredLayout(payload());
  assert.ok(new Set(inputs.map((n) => n.pos[2])).size > 1);
  for (const n of inputs) assert.ok(Math.abs(n.pos[2]) <= 0.6);
});
