import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { scanBusEdges, joinEdgesToManifest, buildStructuralEdges } from '../../server/streamnet.mjs';

test('joinEdgesToManifest drops a synthetic unresolvable agent id and keeps a resolvable one', () => {
  const rawEdges = [
    { from: 'sales.leadgen', to: 'sales.cmo', count: 3 },
    { from: 'sales.leadgen', to: 'ghost.retired_agent', count: 5 },
  ];
  const validAgentIds = new Set(['sales.leadgen', 'sales.cmo']);

  const joined = joinEdgesToManifest(rawEdges, validAgentIds);

  assert.deepEqual(joined, [{ from: 'sales.leadgen', to: 'sales.cmo', count: 3 }]);
});

test('scanBusEdges counts {from,to} pairs from nested bus dirs, skipping schema.json', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'streamnet-bus-'));
  await fsp.mkdir(path.join(dir, 'sales.leadgen'), { recursive: true });
  await fsp.writeFile(path.join(dir, 'schema.json'), JSON.stringify({ not: 'a message' }));
  await fsp.writeFile(
    path.join(dir, 'sales.leadgen', 'msg1.json'),
    JSON.stringify({ from: 'sales.leadgen', to: 'sales.cmo' }),
  );
  await fsp.writeFile(
    path.join(dir, 'sales.leadgen', 'msg2.json'),
    JSON.stringify({ from: 'sales.leadgen', to: 'sales.cmo' }),
  );

  const edges = await scanBusEdges(dir);

  assert.deepEqual(edges, [{ from: 'sales.leadgen', to: 'sales.cmo', count: 2 }]);
});

test('scanBusEdges never throws when the bus dir is missing', async () => {
  const edges = await scanBusEdges('/no/such/bus/dir');
  assert.deepEqual(edges, []);
});

test('buildStructuralEdges produces one edge for an agent reporting to another real agent', () => {
  const rawAgents = [
    { id: 'sales.leadgen', reportsTo: 'sales.cmo' },
    { id: 'sales.cmo', reportsTo: null },
  ];

  const edges = buildStructuralEdges(rawAgents);

  assert.deepEqual(edges, [{ from: 'sales.leadgen', to: 'sales.cmo', kind: 'structural' }]);
});

test('buildStructuralEdges drops an edge whose reportsTo is not a real agent (e.g. board)', () => {
  const rawAgents = [{ id: 'sales.cmo', reportsTo: 'board' }];

  const edges = buildStructuralEdges(rawAgents);

  assert.deepEqual(edges, []);
});

test('buildStructuralEdges produces no edge for reportsTo: null', () => {
  const rawAgents = [{ id: 'sales.cmo', reportsTo: null }];

  const edges = buildStructuralEdges(rawAgents);

  assert.deepEqual(edges, []);
});

test('combined edges carry the correct kind per source (structural vs bus)', () => {
  const rawAgents = [
    { id: 'sales.leadgen', reportsTo: 'sales.cmo' },
    { id: 'sales.cmo', reportsTo: null },
  ];
  const rawBusEdges = [{ from: 'sales.leadgen', to: 'sales.cmo', count: 3 }];
  const validAgentIds = new Set(rawAgents.map((a) => a.id));

  const combined = [
    ...buildStructuralEdges(rawAgents),
    ...joinEdgesToManifest(rawBusEdges, validAgentIds).map((e) => ({ ...e, kind: 'bus' })),
  ];

  assert.deepEqual(combined, [
    { from: 'sales.leadgen', to: 'sales.cmo', kind: 'structural' },
    { from: 'sales.leadgen', to: 'sales.cmo', count: 3, kind: 'bus' },
  ]);
});
