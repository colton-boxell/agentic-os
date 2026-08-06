import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { getFinanceStreams, getProductAnalytics, resetFinanceRegenerationLatch } from '../../server/finance.mjs';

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
  resetFinanceRegenerationLatch();
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(path.join(dir, 'streams_pnl.json'), LEDGER_SCRIPT);
  assert.equal(typeof result.generated, 'string');
  assert.ok(Object.keys(result.streams).includes('products'));
  assert.equal(result.streams.products.lifetime.net, 0);
});

test('getFinanceStreams never throws when ledger.py itself is unreachable', async () => {
  resetFinanceRegenerationLatch();
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getFinanceStreams(
    path.join(dir, 'streams_pnl.json'),
    path.join(dir, 'no-such-script.py'),
  );
  assert.deepEqual(result, { generated: null, streams: {}, total: null });
});

test('getProductAnalytics picks the lexically-latest ga4 snapshot and reads sales', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  await fsp.writeFile(path.join(dir, 'ga4_2026-07-26.json'), JSON.stringify({ sessions: '3' }));
  await fsp.writeFile(path.join(dir, 'ga4_2026-08-02.json'), JSON.stringify({ sessions: '9' }));
  await fsp.writeFile(
    path.join(dir, 'sales.json'),
    JSON.stringify([{ received_at: '2026-08-01T00:00:00 MDT', product_name: 'x', product_id: '1',
      purchase_id: 'p1', price: '10', currency: 'USD', quantity: '1', country: 'CA',
      referrer: '', coupon_code: '' }]),
  );
  const result = await getProductAnalytics(dir);
  assert.equal(result.ga4.sessions, '9');
  assert.equal(result.sales.length, 1);
  assert.equal(result.sales[0].product_name, 'x');
});

test('getProductAnalytics returns nulls/empties when nothing has run yet', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'finance-test-'));
  const result = await getProductAnalytics(dir);
  assert.deepEqual(result, { ga4: null, sales: [] });
});
