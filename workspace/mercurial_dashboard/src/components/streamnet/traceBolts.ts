// Pure geometry/selection helpers for TraceBolts.tsx — kept out of the .tsx so
// they're testable headlessly, the same split layeredLayout.ts/bluePaths.ts use.

import type { LaidOutNode, LayeredLayout } from './layeredLayout';
import type { TaskEvent } from '../../state/store';
import type { SystemState } from '../../theme/tokens';

export type Vec3 = [number, number, number];

const byId = (nodes: LaidOutNode[], id: string) => nodes.find((n) => n.id === id);

/**
 * Three-point path a bolt traces when `agentId` fires: the agent's own input
 * stream node → the agent → the same stream's output node. Returns null when
 * any of the three isn't in the current layout (unplaced agent, or a stream
 * with no input/output row) — callers skip the bolt rather than inventing a
 * position.
 */
export function boltPath(agentId: string, stream: string, layout: LayeredLayout): [Vec3, Vec3, Vec3] | null {
  const input = byId(layout.inputs, stream);
  const agent = byId(layout.agents, agentId);
  const output = byId(layout.outputs, stream);
  if (!input || !agent || !output) return null;
  return [input.pos, agent.pos, output.pos];
}

/** Same kind→state mapping the old GraphHub/usePulseFeed.ts used for pulse colour. */
export function taskState(kind: TaskEvent['kind']): SystemState {
  return kind === 'alert' ? 'error' : kind === 'trigger' ? 'sensing' : 'acting';
}
