// Deterministic layered layout for the streamnet hub. Unlike the old
// GraphHub/graphLayout.ts (force relaxation), positions here are a pure
// function of column membership and index — layer semantics are the point,
// and the same payload must produce the same frame every time.
//
// Five x-columns: inputs (-8) → one sub-column per revenue stream
// (-3..+3) → outputs (+8). The FNV hash is used for z only, so nodes in a
// column aren't perfectly coplanar; x/y stay exactly on their column/row.

import type { StreamNetAgent, StreamNetEdge, StreamNetResponse, StreamNetStream } from './streamNetData';

export interface LaidOutNode {
  id: string;
  label: string;
  pos: [number, number, number];
}

export interface LayeredLayout {
  inputs: LaidOutNode[];
  agents: LaidOutNode[];
  outputs: LaidOutNode[];
  edges: StreamNetEdge[];
}

export const INPUT_X = -8;
export const OUTPUT_X = 8;
export const AGENT_X_SPAN = 6; // agent sub-columns span -3..+3
const COL_HEIGHT = 12;
const Z_SPREAD = 1.2;

/** Deterministic hash → 0..1, the FNV idiom shared with clusterLayout.ts. */
function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10000) / 10000;
}

/** Even spread over COL_HEIGHT, centered on y=0. A lone node sits at 0. */
function columnY(index: number, count: number): number {
  return count < 2 ? 0 : (index / (count - 1) - 0.5) * COL_HEIGHT;
}

function place(id: string, label: string, x: number, index: number, count: number): LaidOutNode {
  return { id, label, pos: [x, columnY(index, count), (hash01(id) - 0.5) * Z_SPREAD] };
}

/**
 * Stream sub-column order comes from the payload's own `inputs` order, which
 * server/streamnet.mjs derives live from /api/finance/streams (i.e. ledger.py's
 * STREAMS, minus `other`) — never a hardcoded list here. Agent streams that
 * aren't a finance stream are appended in sorted order so they still get a
 * stable column.
 */
export function streamOrder(inputs: StreamNetStream[], agents: StreamNetAgent[]): string[] {
  const order = inputs.map((s) => s.id);
  const extra = [...new Set(agents.map((a) => a.stream))].filter((s) => !order.includes(s)).sort();
  return [...order, ...extra];
}

export function layeredLayout(streamnet: StreamNetResponse): LayeredLayout {
  const rawInputs = streamnet.inputs ?? [];
  const rawOutputs = streamnet.outputs ?? [];
  const rawAgents = streamnet.agents ?? [];

  const inputs = rawInputs.map((s, i) => place(s.id, s.id, INPUT_X, i, rawInputs.length));
  const outputs = rawOutputs.map((s, i) => place(s.id, s.id, OUTPUT_X, i, rawOutputs.length));

  const order = streamOrder(rawInputs, rawAgents);
  const agents: LaidOutNode[] = [];
  order.forEach((stream, col) => {
    // Single stream ⇒ centre column; otherwise evenly across the span.
    const x = order.length < 2 ? 0 : (col / (order.length - 1) - 0.5) * AGENT_X_SPAN;
    const inStream = rawAgents.filter((a) => a.stream === stream).sort((a, b) => a.id.localeCompare(b.id));
    inStream.forEach((a, i) => {
      agents.push(place(a.id, a.name ?? a.id, x, i, inStream.length));
    });
  });

  // Edges are already bus-scanned and manifest-joined by the backend; the only
  // filtering left is to nodes this layout actually placed.
  const placed = new Set(agents.map((a) => a.id));
  const edges = (streamnet.edges ?? []).filter((e) => placed.has(e.from) && placed.has(e.to));

  return { inputs, agents, outputs, edges };
}
