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

// Builds each roster agent's observed tool-call chain from a flat event
// history, in first-seen (by ts) op order. Only ops an agent has actually
// emitted appear — topology is observed, never a guessed template (never
// fabricate). Every id in `rosterAgentIds` gets an entry, even with zero
// events, so the caller can render a complete roster with idle agents as
// bare/empty chains rather than omitting them.
//
// `agentProjectMap` (same shape RunTracker.activeRunFor takes: { [manifest
// agentId]: projectDirName }) reconciles the agent-id namespace mismatch
// between event producers: fetch/infer/run_start/run_end events carry a real
// manifest agent id in `event.agent`, but write events (emitProductWrite)
// carry a project directory name instead, and cron self-minted agents carry
// a `<project>_<description>` script basename. For a roster id X, an event
// with `event.agent === E` attributes to X when any of:
//   - E === X (exact match — the existing behavior for fetch/infer/etc.)
//   - agentProjectMap[X] === E (E is X's project dir name — write events)
//   - E === agentProjectMap[X] || E.startsWith(agentProjectMap[X] + '_')
//     (E is a cron self-minted basename following the project's convention)
// Defaults to {} so exact-match-only behavior is unchanged when omitted.
export function buildChainsFromEvents(events, rosterAgentIds, agentProjectMap = {}) {
  const chains = new Map();
  for (const id of rosterAgentIds) chains.set(id, { ops: [], lastEventAt: null });

  const matchesAgent = (id, eventAgent) => {
    if (eventAgent === id) return true;
    const project = agentProjectMap[id];
    if (project === undefined) return false;
    return eventAgent === project || eventAgent.startsWith(`${project}_`);
  };

  const sorted = [...events].sort((a, b) => String(a?.ts ?? '').localeCompare(String(b?.ts ?? '')));
  for (const event of sorted) {
    if (!event || typeof event.agent !== 'string' || typeof event.op !== 'string') continue;
    const id = rosterAgentIds.find((rid) => matchesAgent(rid, event.agent));
    const chain = id !== undefined ? chains.get(id) : undefined;
    if (!chain) continue; // roster is the source of truth for who exists
    if (!chain.ops.includes(event.op)) chain.ops.push(event.op);
    if (!chain.lastEventAt || event.ts > chain.lastEventAt) chain.lastEventAt = event.ts;
  }
  return chains;
}
