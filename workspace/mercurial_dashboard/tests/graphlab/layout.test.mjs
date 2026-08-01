import { test } from 'node:test';
import assert from 'node:assert/strict';
import { graphLayout, normalizeEdges, GALAXY_R, AGENT_R } from '../../src/components/hub/GraphHub/graphLayout.ts';

const nodes = [
  { id: 'a1', label: 'alpha one', community: 0 },
  { id: 'a2', label: 'alpha two', community: 0 },
  { id: 'b1', label: 'beta one', community: 1 },
  { id: 'b2', label: 'beta two', community: 1 },
  { id: 'agent.vera', label: 'Vera', type: 'agent', community: 0 },
];

const edges = [
  { source: 'a1', target: 'a2', weight: 2 },
  { source: 'b1', target: 'b2', weight: 2 },
  { from: 'agent.vera', to: 'a1', weight: 3 },   // from/to variant
  { source: 'a1', target: 'ghost' },              // dangling — must drop
];

test('normalizeEdges drops dangling refs and normalizes from/to', () => {
  const ids = new Set(nodes.map((n) => n.id));
  const out = normalizeEdges(edges, ids);
  assert.equal(out.length, 3);
  assert.ok(out.some((e) => e.s === 'agent.vera' && e.t === 'a1'));
  assert.ok(!out.some((e) => e.t === 'ghost' || e.s === 'ghost'));
});

test('every node gets exactly one finite position, deterministically', () => {
  const a = graphLayout(nodes, edges);
  const b = graphLayout(nodes, edges);
  assert.deepEqual(a, b);
  assert.equal(a.nodes.length + a.agents.length, nodes.length);
  for (const n of [...a.nodes, ...a.agents]) {
    assert.ok(n.pos.every((v) => Number.isFinite(v)), `${n.id} has a non-finite position`);
  }
});

test('agents sit on the shell radius, code nodes stay inside the galaxy', () => {
  const { nodes: laidOut, agents } = graphLayout(nodes, edges);
  for (const a of agents) {
    const r = Math.hypot(...a.pos);
    assert.ok(Math.abs(r - AGENT_R) < 1e-6, `agent ${a.id} radius ${r} != ${AGENT_R}`);
  }
  for (const n of laidOut) {
    const r = Math.hypot(...n.pos);
    assert.ok(r <= GALAXY_R * 1.31, `code node ${n.id} escaped the galaxy at r=${r}`);
  }
});

test('a shared hub link does not collapse every agent onto the same direction', () => {
  // 45 code nodes all pointing at one hub (degree 45, well past a top-40
  // cut in a graph this size) plus one agent-specific node each. If the hub
  // dominated orientation, every agent would land on ~the same spot.
  const hubNodes = Array.from({ length: 44 }, (_, i) => ({ id: `leaf${i}`, label: `leaf ${i}`, community: 2 }));
  const hub = { id: 'hub', label: 'hub', community: 2 };
  const own1 = { id: 'own1', label: 'own1', community: 3 };
  const own2 = { id: 'own2', label: 'own2', community: 4 };
  const agent1 = { id: 'agent.one', label: 'Agent One', type: 'agent', community: 0 };
  const agent2 = { id: 'agent.two', label: 'Agent Two', type: 'agent', community: 0 };

  const bigNodes = [...hubNodes, hub, own1, own2, agent1, agent2];
  const bigEdges = [
    ...hubNodes.map((n) => ({ source: n.id, target: 'hub', weight: 1 })),
    { source: 'agent.one', target: 'hub', weight: 5 },
    { source: 'agent.one', target: 'own1', weight: 1 },
    { source: 'agent.two', target: 'hub', weight: 5 },
    { source: 'agent.two', target: 'own2', weight: 1 },
  ];

  const { agents } = graphLayout(bigNodes, bigEdges);
  const a1 = agents.find((a) => a.id === 'agent.one');
  const a2 = agents.find((a) => a.id === 'agent.two');
  const dist = Math.hypot(a1.pos[0] - a2.pos[0], a1.pos[1] - a2.pos[1], a1.pos[2] - a2.pos[2]);
  assert.ok(dist > 1, `agents with different territories should separate, got dist=${dist}`);
});

test('same-community nodes end up closer than cross-community nodes', () => {
  const { nodes: laidOut } = graphLayout(nodes, edges);
  const byId = new Map(laidOut.map((n) => [n.id, n]));
  const dist = (x, y) => Math.hypot(x.pos[0] - y.pos[0], x.pos[1] - y.pos[1], x.pos[2] - y.pos[2]);
  const withinCommunity = dist(byId.get('a1'), byId.get('a2'));
  const crossCommunity = dist(byId.get('a1'), byId.get('b1'));
  assert.ok(withinCommunity < crossCommunity, `${withinCommunity} should be < ${crossCommunity}`);
});
