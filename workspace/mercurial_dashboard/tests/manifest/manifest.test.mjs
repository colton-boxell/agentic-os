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

test('projectManifestAgent carries division/reportsTo through when set', () => {
  const out = projectManifestAgent('devops.sentinel', {
    name: 'Devops Sentinel',
    division: 'devops',
    reports_to: 'devops.network_coordinator',
    category: 'business',
  });
  assert.equal(out.division, 'devops');
  assert.equal(out.reportsTo, 'devops.network_coordinator');
});

test('projectManifestAgent defaults division/reportsTo when absent', () => {
  const out = projectManifestAgent('engineering.lead', { name: 'Elias Kovac' });
  assert.equal(out.division, 'unassigned');
  assert.equal(out.reportsTo, null);
});
