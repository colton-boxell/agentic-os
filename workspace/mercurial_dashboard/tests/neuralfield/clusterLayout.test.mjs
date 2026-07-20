import { test } from 'node:test';
import assert from 'node:assert/strict';
import { layout } from '../../src/components/hub/NeuralField/clusterLayout.ts';

const agents = [
  { id: 'career.jordan', project: 'career', hasAutomation: true },
  { id: 'career.priya',  project: 'career', hasAutomation: true },
  { id: 'trading.counsel', project: 'trading', hasAutomation: false },
];

test('one cluster per project, deterministic', () => {
  const a = layout(agents);
  const b = layout(agents);
  assert.deepEqual(a, b);                                   // deterministic
  const projects = new Set(a.filter(n => n.kind === 'agent').map(n => n.project));
  assert.deepEqual([...projects].sort(), ['career', 'trading']);
});

test('automation node nests under its agent', () => {
  const nodes = layout(agents);
  const autos = nodes.filter(n => n.kind === 'automation');
  assert.equal(autos.length, 2);                            // only the two with hasAutomation
  assert.ok(autos.every(n => n.parentId && n.parentId.startsWith('career')));
});
