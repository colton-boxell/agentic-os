import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { scanBusEdges, joinEdgesToManifest } from '../../server/streamnet.mjs';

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
