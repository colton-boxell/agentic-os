import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { isAllowedPath, createGate } from '../../server/webhook-gate.mjs';

// ── unit: path prefix matching (the actual security boundary) ──────────────
test('allows /webhook/* and /webhook-test/*', () => {
  assert.equal(isAllowedPath('/webhook/abc'), true);
  assert.equal(isAllowedPath('/webhook-test/abc'), true);
  assert.equal(isAllowedPath('/webhook'), true);
  assert.equal(isAllowedPath('/webhook-test'), true);
});

test('rejects the n8n editor, REST API, and login', () => {
  assert.equal(isAllowedPath('/'), false);
  assert.equal(isAllowedPath('/rest/login'), false);
  assert.equal(isAllowedPath('/api/v1/workflows'), false);
  assert.equal(isAllowedPath('/webhooks/abc'), false); // similar-looking prefix, not the real one
});

// ── integration: gate proxies allowed paths, 404s the rest ─────────────────
async function withServers(t, run) {
  // Stub "n8n" — echoes back the path it received.
  const upstream = http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/plain' });
    res.end(`upstream:${req.url}`);
  });
  await new Promise((r) => upstream.listen(0, '127.0.0.1', r));
  const upstreamPort = upstream.address().port;

  const gate = createGate(upstreamPort);
  await new Promise((r) => gate.listen(0, '127.0.0.1', r));
  const gatePort = gate.address().port;

  t.after(() => {
    gate.close();
    upstream.close();
  });

  return `http://127.0.0.1:${gatePort}`;
}

test('proxies /webhook/* through to n8n', async (t) => {
  const base = await withServers(t);
  const res = await fetch(`${base}/webhook/my-flow`);
  assert.equal(res.status, 200);
  assert.equal(await res.text(), 'upstream:/webhook/my-flow');
});

test('proxies /webhook-test/* through to n8n', async (t) => {
  const base = await withServers(t);
  const res = await fetch(`${base}/webhook-test/my-flow`);
  assert.equal(res.status, 200);
  assert.equal(await res.text(), 'upstream:/webhook-test/my-flow');
});

test('404s the editor root and REST API', async (t) => {
  const base = await withServers(t);
  for (const p of ['/', '/rest/login', '/api/v1/workflows']) {
    const res = await fetch(`${base}${p}`);
    assert.equal(res.status, 404, `expected 404 for ${p}`);
  }
});

test('404s path-traversal attempts out of /webhook', async (t) => {
  const base = await withServers(t);
  const res = await fetch(`${base}/webhook/../rest/login`);
  assert.equal(res.status, 404);
});

test('forwards POST bodies (webhooks are POST/PUT/PATCH)', async (t) => {
  const base = await withServers(t);
  const res = await fetch(`${base}/webhook/my-flow`, { method: 'POST', body: 'hello' });
  assert.equal(res.status, 200);
  assert.equal(await res.text(), 'upstream:/webhook/my-flow');
});
