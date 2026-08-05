import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { getFinanceStreams } from '../../server/finance.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const LEDGER_SCRIPT = path.resolve(
  __dirname,
  '../../../accounting_and_forecast_new/scripts/ledger.py',
);

test('getFinanceStreams reads an existing streams_pnl.json verbatim', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const fixture = {
    generated: '2026-08-04T00:00:00-06:00',
    streams: { products: { lifetime: { revenue: 10, expected: 0, cost: 2.5, net: 7.5 } } },
    total: { lifetime: { revenue: 10, expected: 0, cost: 2.5, net: 7.5 } },
  };
  await fsp.writeFile(path.join(dir, 'streams_pnl.json'), JSON.stringify(fixture));
  const result = await getFinanceStreams(path.join(dir, 'streams_pnl.json'), LEDGER_SCRIPT);
  assert.deepEqual(result, fixture);
});

test('getFinanceStreams regenerates via ledger.py when the file is missing', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(path.join(dir, 'streams_pnl.json'), LEDGER_SCRIPT);
  assert.equal(typeof result.generated, 'string');
  assert.ok(Object.keys(result.streams).includes('products'));
  assert.equal(result.streams.products.lifetime.net, 0);
});

test('getFinanceStreams never throws when ledger.py itself is unreachable', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(
    path.join(dir, 'streams_pnl.json'),
    path.join(dir, 'no-such-script.py'),
  );
  assert.deepEqual(result, { generated: null, streams: {}, total: null });
});
