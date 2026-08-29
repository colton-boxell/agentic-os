import { useEffect, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { useMercurial } from '../../state/store';

/** Server beat interval — agentic-bridge.mjs broadcasts `heartbeat` every 5s. */
export const HEARTBEAT_MS = 5000;

/**
 * One frame of the phase ramp. Elapsed time since the last beat, clamped at the
 * interval so a late/dropped beat parks the pulse at full phase instead of
 * running away. Pure so the ramp can be tested without an R3F render context.
 */
export function advanceElapsed(elapsedMs: number, deltaMs: number): number {
  return Math.min(HEARTBEAT_MS, elapsedMs + Math.max(0, deltaMs));
}

/** 0..1 phase for an elapsed-since-beat value. */
export function phaseOf(elapsedMs: number): number {
  return Math.min(1, Math.max(0, elapsedMs / HEARTBEAT_MS));
}

/**
 * Smooth 0..1 phase interpolated client-side between the 5s server beats.
 * Driven by useFrame's delta (not a raw clock read), and reset to 0 whenever a
 * new heartbeat tick lands, so the ramp stays in step with the server.
 * Returned as a ref — reading it in useFrame keeps the pulse off the React
 * render path entirely.
 */
export function useHeartbeatPhase(): React.MutableRefObject<number> {
  const tick = useMercurial((s) => s.heartbeatTick);
  const elapsed = useRef(0);
  const phase = useRef(0);

  useEffect(() => { elapsed.current = 0; phase.current = 0; }, [tick]);

  useFrame((_, delta) => {
    elapsed.current = advanceElapsed(elapsed.current, delta * 1000);
    phase.current = phaseOf(elapsed.current);
  });

  return phase;
}
