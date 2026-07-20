import { readFile, stat } from 'node:fs/promises';

const TS_RE = /^\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)/;

/** Count log lines whose leading ISO timestamp is within windowDays of now. */
export function countLinesInWindow(lines, now, windowDays) {
  const cutoff = now - windowDays * 86400_000;
  let count = 0;
  let lastTs = null;
  for (const line of lines) {
    const m = TS_RE.exec(line);
    if (!m) continue;
    const t = Date.parse(m[1]);
    if (Number.isNaN(t) || t < cutoff) continue;
    count += 1;
    if (!lastTs || t > Date.parse(lastTs)) lastTs = m[1];
  }
  return { count, lastTs };
}

/**
 * Build the /api/usage payload from manifest agents (each may have automation.log).
 *
 * Weight signal = log volume (non-blank line count) + recency (file mtime). The
 * OS's agent logs don't use a consistent leading-ISO-timestamp format (some are
 * `[tag] msg`, some `[YYYY-MM-DD HH:MM:SS] ...`), so per-line timestamp windowing
 * (`countLinesInWindow`) can't see them. Line-count + mtime is format-agnostic;
 * the client's recency decay (τ≈7d, on lastTs=mtime) supplies the "fade when
 * quiet" the hard window was meant to give. `windowDays` is echoed for the client.
 */
export async function countUsage(agents, now, windowDays, osRoot) {
  const usage = [];
  for (const [agentId, a] of Object.entries(agents)) {
    const rel = a?.automation?.log;
    if (!rel) continue;
    const path = rel.startsWith('/') ? rel : `${osRoot}/${rel}`;
    let count = 0;
    let lastTs = null;
    try {
      const content = await readFile(path, 'utf8');
      count = content ? content.split('\n').filter((l) => l.trim()).length : 0;
      lastTs = (await stat(path)).mtime.toISOString();
    } catch {
      // no log yet → count 0, lastTs null
    }
    usage.push({ agentId, count, lastTs });
  }
  return { window_days: windowDays, usage };
}
