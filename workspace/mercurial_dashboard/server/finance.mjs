import fsp from 'node:fs/promises';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFilePromise = promisify(execFile);

const EMPTY_REPORT = { generated: null, streams: {}, total: null };

/**
 * Read the ledger's streams_pnl.json, regenerating it once via `ledger.py
 * report` if it doesn't exist yet (fresh deployment, cron hasn't run). Never
 * throws — a broken ledger must not take down the dashboard's health.
 */
export async function getFinanceStreams(streamsJsonPath, ledgerScriptPath) {
  try {
    return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
  } catch {
    // Missing or unreadable — try regenerating once via the ledger CLI,
    // pointed at this file's own directory (ledger.py's AOS_FINANCE_DIR
    // override) so tests never touch the real data/finance/.
    try {
      await execFilePromise('python3', [ledgerScriptPath, 'report'], {
        env: { ...process.env, AOS_FINANCE_DIR: path.dirname(streamsJsonPath) },
      });
      return JSON.parse(await fsp.readFile(streamsJsonPath, 'utf8'));
    } catch {
      return EMPTY_REPORT;
    }
  }
}
