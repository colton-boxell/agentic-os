// Pure geometry/selection helpers for TraceBolts.tsx — kept out of the .tsx so
// they're testable headlessly, the same split pipelineLayout.ts/bluePaths.ts use.

import type { LaidOutNode, LayeredLayout } from './pipelineLayout';
import type { TaskEvent } from '../../state/store';
import type { SystemState } from '../../theme/tokens';

export type Vec3 = [number, number, number];

const byId = (nodes: LaidOutNode[], id: string) => nodes.find((n) => n.id === id);

/**
 * Three-point path a bolt traces when `agentId` fires: the previous pipeline
 * stage marker → the agent's own position → the next stage marker (i.e. the
 * agent's own stage's neighbours on the spine, not a fixed input/output
 * layer — there is no single global input/output any more, every stage is
 * both). Returns null when the agent isn't docked on a stage (a support-cloud
 * agent) or the stage id isn't in the current layout — callers skip the bolt
 * rather than inventing a position.
 */
export function boltPath(agentId: string, stageId: string, layout: LayeredLayout): [Vec3, Vec3, Vec3] | null {
  const agent = byId(layout.agents, agentId);
  const idx = layout.stages.findIndex((s) => s.id === stageId);
  if (!agent || idx < 0) return null;
  const from = layout.stages[Math.max(0, idx - 1)];
  const to = layout.stages[Math.min(layout.stages.length - 1, idx + 1)];
  return [from.pos, agent.pos, to.pos];
}

/** Same kind→state mapping the old GraphHub/usePulseFeed.ts used for pulse colour. */
export function taskState(kind: TaskEvent['kind']): SystemState {
  return kind === 'alert' ? 'error' : kind === 'trigger' ? 'sensing' : 'acting';
}
