import { test } from 'node:test';
import assert from 'node:assert/strict';
import { HeatField } from '../../src/components/hub/NeuralField/mindsEyeFocus.ts';

const nodes = [
  { id: 'a', pos: [ 5, 0, 0] },
  { id: 'b', pos: [-5, 0, 0] },
];

test('focus points toward the hottest region', () => {
  const hf = new HeatField();
  hf.deposit('a', 1);
  const { center, intensity } = hf.focus(nodes);
  assert.ok(center[0] > 0, 'focus x should lean toward node a (+x)');
  assert.ok(intensity > 0);
});

test('decay reduces intensity toward zero', () => {
  const hf = new HeatField();
  hf.deposit('a', 1);
  hf.decay(100);                       // long dt
  const { intensity } = hf.focus(nodes);
  assert.ok(intensity < 0.01);
});
