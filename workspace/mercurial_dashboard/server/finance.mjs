import fsp from 'node:fs/promises';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFilePromise = promisify(execFile);

const EMPTY_REPORT = { generated: null, streams: {}, total: null };

// ponytail: module-level latch, not per-call retry/backoff — once a
// regeneration attempt fails, every subsequent call (e.g. PipelineCanvas's
// 30s poll) skips straight to EMPTY_REPORT instead of re-spawning python3
// forever. Upgrade to a timed retry if the ledger becomes self-healing.
let regenerationFailed = false;

/** Test-only: clear the regeneration latch so each test starts clean. */
export function resetFinanceRegenerationLatch() {
  regenerationFailed = false;
}

/** Whether the module-level regeneration latch has tripped (see above). */
export function isFinanceRegenerationFailed() {
  return regenerationFailed;
}

/**
 * Read the ledger's streams_pnl.json, regenerating it once via `ledger.py
 * report` if it doesn't exist yet (fresh deployment, cron hasn't run). Never
 * throws — a broken ledger must not take down the dashboard's health.
 */
export async function getFinanceStreams(streamsJsonPath, ledgerScriptPath) {
  try {
    return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
  } catch {
    if (regenerationFailed) return EMPTY_REPORT;
    // Missing or unreadable — try regenerating once via the ledger CLI,
    // pointed at this file's own directory (ledger.py's AOS_FINANCE_DIR
    // override) so tests never touch the real data/finance/.
    try {
      await execFilePromise('python3', [ledgerScriptPath, 'report'], {
        env: { ...process.env, AOS_FINANCE_DIR: path.dirname(streamsJsonPath) },
      });
      return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
    } catch {
      regenerationFailed = true;
      return EMPTY_REPORT;
    }
  }
}

const GA4_FILE_RE = /^ga4_\d{4}-\d{2}-\d{2}\.json$/;

/**
 * Latest weekly GA4 snapshot (payhip_ga4.py writes ga4_<date>.json + a
 * ga4_latest.md rendering, never a ga4_latest.json — so callers must glob
 * and take the newest dated file, not read a "latest" filename). Shared by
 * getProductAnalytics below and streamnet.mjs::getTraffic so there's one
 * implementation of "which GA4 snapshot is current."
 */
export async function getLatestGa4(analyticsDir) {
  try {
    const files = (await fsp.readdir(analyticsDir)).filter((f) => GA4_FILE_RE.test(f)).sort();
    if (files.length === 0) return null;
    return JSON.parse(await fsp.readFile(path.join(analyticsDir, files[files.length - 1]), 'utf8'));
  } catch {
    return null; // directory doesn't exist yet
  }
}

/**
 * Latest weekly GA4 snapshot + accumulated Payhip webhook sales, both from
 * research_synthesis/marketing/analytics/. Missing files are the expected
 * steady state until the first real snapshot/sale lands, not an error.
 */
export async function getProductAnalytics(analyticsDir) {
  const ga4 = await getLatestGa4(analyticsDir);

  let sales = [];
  try {
    sales = JSON.parse(await fsp.readFile(path.join(analyticsDir, 'sales.json'), 'utf8'));
  } catch { /* no sales recorded yet */ }

  return { ga4, sales };
}
