import { test } from 'node:test';
import assert from 'node:assert/strict';
import { projectManifestAgent } from '../../server/manifest.mjs';

test('projectManifestAgent carries an explicit stream through', () => {
  const out = projectManifestAgent('sales.leadgen', { name: 'Mara Chen', stream: 'website_leads' });
  assert.equal(out.stream, 'website_leads');
});

test('projectManifestAgent defaults stream to platform when absent', () => {
  const out = projectManifestAgent('engineering.lead', { name: 'Elias Kovac' });
  assert.equal(out.stream, 'platform');
});
