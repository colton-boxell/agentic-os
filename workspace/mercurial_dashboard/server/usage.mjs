import { readFile } from 'node:fs/promises';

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

/** Build the /api/usage payload from manifest agents (each may have automation.log). */
export async function countUsage(agents, now, windowDays, osRoot) {
  const usage = [];
  for (const [agentId, a] of Object.entries(agents)) {
    const rel = a?.automation?.log;
    if (!rel) continue;
    const path = rel.startsWith('/') ? rel : `${osRoot}/${rel}`;
    let lines = [];
    try {
      lines = (await readFile(path, 'utf8')).split('\n');
    } catch {
      // no log yet → count 0
    }
    const { count, lastTs } = countLinesInWindow(lines, now, windowDays);
    usage.push({ agentId, count, lastTs });
  }
  return { window_days: windowDays, usage };
}
