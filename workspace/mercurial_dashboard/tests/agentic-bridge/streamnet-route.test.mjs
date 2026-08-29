import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

// Route-level test for GET /api/streamnet. No existing test in this repo
// starts the real agentic-bridge HTTP server, so this follows the closest
// precedent (tests/n8n/webhook-gate.test.mjs spins up real servers) — here
// spawning the bridge as a child process against a scratch OS_ROOT, since
// the bridge module has top-level side effects (fs.watch, server.listen) on
// import and isn't structured for in-process testing like webhook-gate.mjs.

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BRIDGE = path.join(__dirname, '../../server/agentic-bridge.mjs');

async function startBridge(t) {
  const osRoot = await fsp.mkdtemp(path.join(os.tmpdir(), 'bridge-streamnet-'));
  const port = 20000 + Math.floor(Math.random() * 10000);
  const child = spawn(process.execPath, [BRIDGE], {
    env: { ...process.env, OS_ROOT: osRoot, BRIDGE_PORT: String(port) },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  await new Promise((resolve, reject) => {
    let out = '';
    const onData = (d) => {
      out += d.toString();
      if (out.includes('listening on')) { child.stdout.off('data', onData); resolve(); }
    };
    child.stdout.on('data', onData);
    child.on('error', reject);
    child.on('exit', (code) => reject(new Error(`bridge exited early (${code}): ${out}`)));
  });

  t.after(() => child.kill());
  return `http://127.0.0.1:${port}`;
}

test('GET /api/streamnet returns the buildStreamNet top-level shape', async (t) => {
  const base = await startBridge(t);
  const res = await fetch(`${base}/api/streamnet`);
  assert.equal(res.status, 200);
  const body = await res.json();
  for (const key of ['inputs', 'agents', 'edges', 'outputs', 'crm', 'traffic', 'gates', 'rules', 'freshness']) {
    assert.ok(key in body, `missing key: ${key}`);
  }
});
