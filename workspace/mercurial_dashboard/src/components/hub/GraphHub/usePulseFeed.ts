import { useEffect, useRef, useState } from 'react';
import { useMercurial } from '../../../state/store';
import type { SystemState } from '../../../theme/tokens';

export interface Pulse { id: string; agentId: string; kind: SystemState; startedAt: number }

const PULSE_TTL_MS = 1000;
const DEMO_INTERVAL_MS = 1800;
const IDLE_FALLBACK_MS = 5000; // no matching task in this long → demo ticker takes over

/**
 * Live agent activity for the beam pulses, read off the same `tasks` ring
 * buffer (fed by the app's single /events connection) the rest of the
 * dashboard already uses — no second SSE connection here. Most of
 * graphify's agent-node ids don't correspond to a manifest agent id
 * (graphify invents its own per-script ids during extraction), so real
 * matches are rare. The idle check tracks the last MATCH, not the last task
 * of any kind, so the synthetic ticker actually kicks in instead of going
 * quiet under real system activity that never happens to match.
 */
export function usePulseFeed(agentIds: string[]): Pulse[] {
  const tasks = useMercurial((s) => s.tasks);
  const [pulses, setPulses] = useState<Pulse[]>([]);
  const lastSeenTs = useRef<string | null>(null);
  const lastMatchAt = useRef(0);
  const idsRef = useRef(agentIds);
  idsRef.current = agentIds;

  const spawn = (agentId: string, kind: SystemState) => {
    const now = Date.now();
    setPulses((p) => [
      ...p.filter((x) => now - x.startedAt < PULSE_TTL_MS),
      { id: crypto.randomUUID(), agentId, kind, startedAt: now },
    ]);
  };

  useEffect(() => {
    const latest = tasks[tasks.length - 1];
    if (!latest || latest.ts === lastSeenTs.current) return;
    lastSeenTs.current = latest.ts;
    if (idsRef.current.includes(latest.agentId)) {
      lastMatchAt.current = Date.now();
      const kind: SystemState = latest.kind === 'alert' ? 'error' : latest.kind === 'trigger' ? 'sensing' : 'acting';
      spawn(latest.agentId, kind);
    }
  }, [tasks]);

  useEffect(() => {
    const ticker = setInterval(() => {
      if (Date.now() - lastMatchAt.current > IDLE_FALLBACK_MS) {
        const ids = idsRef.current;
        if (ids.length) spawn(ids[Math.floor(Math.random() * ids.length)], 'acting');
      }
    }, DEMO_INTERVAL_MS);
    return () => clearInterval(ticker);
  }, []);

  return pulses;
}
