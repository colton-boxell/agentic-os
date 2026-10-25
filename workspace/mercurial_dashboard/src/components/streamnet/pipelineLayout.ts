// Deterministic layout for the pipeline-spine hub — replaces the old
// stream-column layeredLayout.ts (23 of 26 manifest agents were tagged
// `stream: platform`, so that layout rendered as one blob plus empty
// columns; see PATTERNS.md's StreamNet section for the prior design).
//
// Nine pipeline.mjs stages (feeds -> revenue) sit evenly along a spine from
// INPUT_X to OUTPUT_X. Each stage's owning agents (pipeline.mjs's
// STAGE_AGENTS, echoed back per-stage in /api/pipeline) dock just below
// their stage marker; every other manifest agent (secops, legal, devops,
// engineering.lead/platform/automation — none of which sit on the daily
// chain) forms a dimmed "support cloud" further below, clustered by
// division exactly the way the old layout clustered agents within a stream
// column (same hash01/ring/jitter idiom, reused verbatim).
//
// Kept identical to the old file on purpose, for the sake of every other
// component in this directory (BusEdges/LayerNodes/BluePaths/TraceBolts)
// that only needs positions, not stream semantics:
//   - LaidOutNode / LayeredLayout shapes
//   - INPUT_X / OUTPUT_X (now spine ends, not input/output-layer x)
//   - divisionColor()
// `outputs` is a single-element array — the last stage ('revenue') — so
// bluePaths.ts's existing chinook_brief-output lookup becomes a
// revenue-stage lookup with a one-line change there, nothing else.

import * as THREE from 'three';
import type { StreamNetAgent, StreamNetEdge, StreamNetResponse, PipelineResponse } from './streamNetData';
import { palette } from '../../theme/tokens';

export interface LaidOutNode {
  id: string;
  label: string;
  pos: [number, number, number];
  division?: string;
  /** Pipeline stage id this agent is docked under; absent for support-cloud agents. */
  stage?: string;
}

export interface LayeredLayout {
  inputs: LaidOutNode[];
  agents: LaidOutNode[];
  outputs: LaidOutNode[];
  edges: StreamNetEdge[];
  /** The 9 stage markers themselves, in pipeline order — spine backbone + bolt endpoints. */
  stages: LaidOutNode[];
}

export const INPUT_X = -12;
export const OUTPUT_X = 12;
const CLOUD_Y = -6; // support-cloud agents sit well below the spine
const CLOUD_RING_R = 5;
const DOCK_Y_STEP = 1.1; // vertical stacking for agents docked under one stage
const JITTER_R = 0.6;

/** Deterministic hash -> 0..1, the FNV idiom shared with the old layeredLayout.ts. */
function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10000) / 10000;
}

function stageX(index: number, count: number): number {
  return count < 2 ? 0 : INPUT_X + (index / (count - 1)) * (OUTPUT_X - INPUT_X);
}

/** Ranks `allDivisions` (sorted, stable) and lerps ember[400] -> volt[400] by rank. */
export function divisionColor(division: string, allDivisions: string[]): string {
  const sorted = [...allDivisions].sort();
  const rank = sorted.indexOf(division);
  const t = sorted.length < 2 ? 0 : rank / (sorted.length - 1);
  const c = new THREE.Color(palette.ember[400]).lerp(new THREE.Color(palette.volt[400]), t);
  return `#${c.getHexString()}`;
}

function dockAgents(byId: Map<string, StreamNetAgent>, stageAgentIds: string[], x: number): LaidOutNode[] {
  return stageAgentIds
    .filter((id) => byId.has(id))
    .sort()
    .map((id, i) => {
      const a = byId.get(id)!;
      const jz = (hash01(`${id}:z`) - 0.5) * JITTER_R;
      return { id, label: a.name ?? id, pos: [x, -DOCK_Y_STEP * (i + 1), jz], division: a.division };
    });
}

/** Unattached agents (not on any pipeline stage) clustered by division on a
 *  ring well below the spine — same seed-ring + per-agent jitter idiom the
 *  old layeredLayout.ts used for in-column division clustering. */
function placeSupportCloud(agents: StreamNetAgent[]): LaidOutNode[] {
  const divisions = [...new Set(agents.map((a) => a.division))].sort();
  const seed = new Map<string, [number, number]>(); // division -> [x, y]
  divisions.forEach((d, i) => {
    const angle = (2 * Math.PI * i) / divisions.length;
    seed.set(d, [
      INPUT_X + ((i + 0.5) / divisions.length) * (OUTPUT_X - INPUT_X),
      CLOUD_Y + CLOUD_RING_R * 0.4 * Math.sin(angle),
    ]);
  });
  return agents.map((a) => {
    const [seedX, seedY] = seed.get(a.division) ?? [0, CLOUD_Y];
    const jx = (hash01(`${a.id}:x`) - 0.5) * JITTER_R * 3;
    const jz = (hash01(`${a.id}:z`) - 0.5) * JITTER_R * 3;
    return { id: a.id, label: a.name ?? a.id, pos: [seedX + jx, seedY, jz], division: a.division };
  });
}

export function pipelineLayout(streamnet: StreamNetResponse, pipeline: PipelineResponse): LayeredLayout {
  const rawAgents = streamnet.agents ?? [];
  const byId = new Map(rawAgents.map((a) => [a.id, a]));
  const pipelineStages = pipeline.stages ?? [];

  const stages: LaidOutNode[] = pipelineStages.map((s, i) => ({
    id: s.id,
    label: s.label,
    pos: [stageX(i, pipelineStages.length), 0, 0],
  }));

  const dockedIds = new Set<string>();
  const agents: LaidOutNode[] = [];
  pipelineStages.forEach((s, i) => {
    const docked = dockAgents(byId, s.agents ?? [], stageX(i, pipelineStages.length));
    docked.forEach((n) => { dockedIds.add(n.id); agents.push({ ...n, stage: s.id }); });
  });

  const unattached = rawAgents.filter((a) => !dockedIds.has(a.id));
  agents.push(...placeSupportCloud(unattached));

  return {
    // First/last stage ids are 'feeds'/'revenue' by construction (pipeline.mjs's
    // STAGE_LABELS key order) — bluePaths.ts's traffic-sink lookup targets
    // 'revenue' directly, no remapping needed here.
    inputs: stages.slice(0, 1),
    outputs: stages.slice(-1),
    agents,
    stages,
    edges: streamnet.edges ?? [],
  };
}
