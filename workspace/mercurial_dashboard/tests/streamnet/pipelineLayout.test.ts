// Run via `npm run test:unit` (node --import tsx --test).
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  pipelineLayout,
  divisionColor,
  INPUT_X,
  OUTPUT_X,
} from '../../src/components/streamnet/pipelineLayout.ts';
import type { StreamNetResponse, PipelineResponse } from '../../src/components/streamnet/streamNetData.ts';

const streamnet = (): StreamNetResponse => ({
  inputs: [], outputs: [],
  agents: [
    { id: 'engineering.orion', name: 'Orion', stream: 'chinook_brief', division: 'engineering' },
    { id: 'engineering.editor', name: 'Editor', stream: 'chinook_brief', division: 'engineering' },
    { id: 'devops.network_coordinator', name: 'Ren', stream: 'platform', division: 'devops' },
    { id: 'secops.lead', name: 'Secops Lead', stream: 'platform', division: 'secops' },
    { id: 'legal.counsel', name: 'Counsel', stream: 'platform', division: 'legal' },
  ],
  edges: [
    { from: 'engineering.orion', to: 'engineering.editor', count: 3, kind: 'bus' },
    { from: 'secops.lead', to: 'ghost.agent', count: 1, kind: 'bus' },
  ],
  crm: {}, traffic: {}, gates: null, rules: [], freshness: [],
});

const pipeline = (): PipelineResponse => ({
  today: '2026-09-03',
  stages: [
    { id: 'feeds', label: 'Feeds', agents: [], ok: true, at: null, count: 8, detail: null },
    { id: 'ren', label: 'Ren', agents: ['devops.network_coordinator'], ok: true, at: null, count: 1, detail: null },
    { id: 'orion', label: 'Orion', agents: ['engineering.orion'], ok: true, at: null, count: 3, detail: null },
    { id: 'editor', label: 'Editor', agents: ['engineering.editor'], ok: true, at: null, count: 2, detail: null },
    { id: 'brief', label: 'Brief', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'approve', label: 'Approve', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'publish', label: 'Publish', agents: [], ok: true, at: null, count: 1, detail: null },
    { id: 'views', label: 'Views', agents: [], ok: false, at: null, count: 0, detail: null },
    { id: 'revenue', label: 'Revenue', agents: [], ok: false, at: null, count: 0, detail: null },
  ],
  days: [],
});

test('9 stage markers span from INPUT_X to OUTPUT_X in pipeline order', () => {
  const { stages } = pipelineLayout(streamnet(), pipeline());
  assert.deepEqual(stages.map((s) => s.id),
    ['feeds', 'ren', 'orion', 'editor', 'brief', 'approve', 'publish', 'views', 'revenue']);
  assert.equal(stages[0].pos[0], INPUT_X);
  assert.equal(stages.at(-1)!.pos[0], OUTPUT_X);
  // strictly increasing x
  for (let i = 1; i < stages.length; i++) assert.ok(stages[i].pos[0] > stages[i - 1].pos[0]);
});

test('inputs/outputs are the first/last stage, single-element (feeds/revenue)', () => {
  const { inputs, outputs, stages } = pipelineLayout(streamnet(), pipeline());
  assert.deepEqual(inputs, [stages[0]]);
  assert.equal(outputs.length, 1);
  assert.equal(outputs[0].id, 'revenue');
});

test('agents named on a stage dock at that stage\'s x and carry a `stage` tag', () => {
  const { agents } = pipelineLayout(streamnet(), pipeline());
  const orion = agents.find((a) => a.id === 'engineering.orion')!;
  const ren = agents.find((a) => a.id === 'devops.network_coordinator')!;
  assert.equal(orion.stage, 'orion');
  assert.equal(ren.stage, 'ren');
  // Orion's stage sits right of Ren's on the spine.
  assert.ok(orion.pos[0] > ren.pos[0]);
});

test('agents on no pipeline stage land in the dimmed support cloud, untagged', () => {
  const { agents } = pipelineLayout(streamnet(), pipeline());
  const secops = agents.find((a) => a.id === 'secops.lead')!;
  const counsel = agents.find((a) => a.id === 'legal.counsel')!;
  assert.equal(secops.stage, undefined);
  assert.equal(counsel.stage, undefined);
  // Support cloud sits below the spine (y=0).
  assert.ok(secops.pos[1] < 0);
});

test('every manifest agent is placed exactly once', () => {
  const { agents } = pipelineLayout(streamnet(), pipeline());
  assert.equal(agents.length, streamnet().agents.length);
  assert.equal(new Set(agents.map((a) => a.id)).size, agents.length);
});

test('edges pass through unfiltered — pipelineLayout does no edge filtering of its own', () => {
  const data = streamnet();
  const { edges } = pipelineLayout(data, pipeline());
  assert.deepEqual(edges, data.edges);
});

test('layout is deterministic across calls', () => {
  assert.deepEqual(pipelineLayout(streamnet(), pipeline()), pipelineLayout(streamnet(), pipeline()));
});

test('divisionColor ranks divisions into distinct, deterministic colors', () => {
  const all = ['engineering', 'sales'];
  const c1 = divisionColor('sales', all);
  const c2 = divisionColor('engineering', all);
  assert.notEqual(c1, c2);
  assert.equal(divisionColor('sales', all), c1);
  assert.match(c1, /^#[0-9a-f]{6}$/);

  // Single-division list: no divide-by-zero, no crash.
  const one = divisionColor('sales', ['sales']);
  assert.match(one, /^#[0-9a-f]{6}$/);
});
