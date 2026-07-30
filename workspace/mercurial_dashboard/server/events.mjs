/**
 * events.mjs — pure logic for the tool-call event stream. Imported by
 * agentic-bridge.mjs (live SSE collector) and by tests/events/*.test.mjs.
 */

export function parseEventLine(line) {
  if (!line || !line.trim()) return null;
  try {
    const obj = JSON.parse(line);
    if (typeof obj.run_id !== 'string' || typeof obj.op !== 'string') return null;
    return obj;
  } catch {
    return null;
  }
}

// Parses one bus.log line, e.g.:
//   2026-07-26T07:00:01.58-06:00\tagent=bus\taction=send\toutcome=ok\tdetail=...\trun_id=r2
// Returns null when run_id is absent — an uninstrumented sender's bus traffic
// cannot be attributed to a run, so it is not surfaced as a tool_call event.
export function parseBusLogLine(line) {
  if (!line || !line.trim()) return null;
  const parts = line.split('\t');
  if (parts.length < 4) return null;
  const ts = parts[0];
  const fields = {};
  for (const part of parts.slice(1)) {
    const eq = part.indexOf('=');
    if (eq === -1) continue;
    fields[part.slice(0, eq)] = part.slice(eq + 1);
  }
  if (!fields.run_id) return null;
  return {
    ts,
    run_id: fields.run_id,
    agent: 'bus',
    op: 'emit',
    outcome: fields.outcome ?? 'ok',
    detail: fields.detail ?? '',
  };
}

// Tracks open runs (run_start seen, no run_end yet) so a synthetic 'write'
// event (from fs.watch, which knows no run_id) can be attributed to the run
// most likely responsible. Ceiling: fs.watch has no run_id of its own, so
// concurrent runs for the same agent are attributed to the most recently
// started one — accepted per the design's known-ceilings section.
export class RunTracker {
  constructor() {
    this._open = new Map(); // run_id -> { agent, startedAtMs }
  }

  onEvent(event) {
    if (event.op === 'run_start') {
      this._open.set(event.run_id, { agent: event.agent, startedAtMs: Date.parse(event.ts) });
    } else if (event.op === 'run_end') {
      this._open.delete(event.run_id);
    }
  }

  // Most recently started still-open run attributable to `project`, or null.
  // A run's info.agent (raw AOS_AGENT_ID) matches `project` (a data/workspace
  // directory name) via any of three namespaces:
  //   - exact match (self-minted script basename == project dir, e.g. amazon_storefront)
  //   - agentProjectMap[info.agent] === project (Vera-launched dotted manifest
  //     id, e.g. "career.priya" -> project "career", per system/manifest.json)
  //   - info.agent starts with `project + '_'` (cron self-minted basename
  //     following the <project>_<description>.sh convention, e.g.
  //     "career_market_search" -> project "career")
  // agentProjectMap is caller-supplied (built from manifest.json) so this
  // module stays pure/testable — it does no disk I/O of its own.
  activeRunFor(project, atMs, agentProjectMap = {}) {
    let best = null;
    for (const [runId, info] of this._open) {
      const matches =
        info.agent === project ||
        agentProjectMap[info.agent] === project ||
        info.agent.startsWith(`${project}_`);
      if (!matches) continue;
      if (info.startedAtMs > atMs) continue; // started after the query time
      if (!best || info.startedAtMs > best.startedAtMs) best = { runId, startedAtMs: info.startedAtMs };
    }
    return best ? best.runId : null;
  }

  toJSON() {
    return [...this._open.entries()].map(([runId, info]) => ({ run_id: runId, ...info }));
  }
}
