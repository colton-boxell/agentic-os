// Deterministic layout for the graphify constellation prototype. graph.json
// carries neither coordinates nor a centrality field, so both are derived
// here: degree stands in for importance, community drives clustering.

export interface GraphNode {
  id: string;
  label: string;
  type?: string;
  community: number;
  source_file?: string;
  properties?: Record<string, unknown>;
}

/** Whatever edge shape the source throws at us — normalizeEdges cleans it up. */
export interface RawEdge {
  s?: string; t?: string;
  source?: string; target?: string;
  from?: string; to?: string;
  w?: number; weight?: number;
}

export interface Edge { s: string; t: string; w: number }

export interface LaidOutNode {
  id: string;
  label: string;
  isGod: boolean;
  community: number;
  degree: number;
  source_file?: string;
  pos: [number, number, number];
}

export interface LaidOutAgent extends LaidOutNode {
  beamTargets: string[];
}

export interface GraphLayoutResult {
  nodes: LaidOutNode[];
  agents: LaidOutAgent[];
  edges: Edge[]; // code-code edges only, already filtered to laid-out nodes
}

export const GALAXY_R = 6;
export const AGENT_R = GALAXY_R * 1.6;
const CLUSTER_SPREAD = 1.4;
const CODE_MAX_R = GALAXY_R * 1.3;
const ITERATIONS = 60;
const GOD_TOP_N = 40;
const MAX_BEAMS = 12;

type Vec3 = [number, number, number];

// Deterministic hash → 0..1, mirrors clusterLayout.ts's FNV idiom.
function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10000) / 10000;
}

function fibonacciSphere(i: number, n: number, radius: number): Vec3 {
  if (n <= 1) return [radius, 0, 0];
  const golden = Math.PI * (3 - Math.sqrt(5));
  const y = 1 - (i / (n - 1)) * 2;
  const r = Math.sqrt(Math.max(0, 1 - y * y));
  const theta = golden * i;
  return [Math.cos(theta) * r * radius, y * radius, Math.sin(theta) * r * radius];
}

function add(a: Vec3, b: Vec3, k = 1): Vec3 { return [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k]; }
function sub(a: Vec3, b: Vec3): Vec3 { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
function len(a: Vec3): number { return Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); }
function norm(a: Vec3): Vec3 { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }

/** Normalizes source/target field variants to {s,t,w} and drops dangling refs. */
export function normalizeEdges(raw: RawEdge[], ids: Set<string>): Edge[] {
  const out: Edge[] = [];
  for (const e of raw) {
    const s = e.s ?? e.source ?? e.from;
    const t = e.t ?? e.target ?? e.to;
    if (!s || !t || !ids.has(s) || !ids.has(t)) continue;
    out.push({ s, t, w: e.w ?? e.weight ?? 1 });
  }
  return out;
}

export function graphLayout(nodesIn: GraphNode[], rawEdges: RawEdge[]): GraphLayoutResult {
  const ids = new Set(nodesIn.map((n) => n.id));
  const edges = normalizeEdges(rawEdges, ids);

  const degree = new Map<string, number>();
  for (const n of nodesIn) degree.set(n.id, 0);
  for (const e of edges) {
    degree.set(e.s, (degree.get(e.s) ?? 0) + 1);
    degree.set(e.t, (degree.get(e.t) ?? 0) + 1);
  }

  const codeNodes = nodesIn.filter((n) => n.type !== 'agent');
  const agentNodes = nodesIn.filter((n) => n.type === 'agent');
  const codeIds = new Set(codeNodes.map((n) => n.id));
  const codeEdges = edges.filter((e) => codeIds.has(e.s) && codeIds.has(e.t));

  const godThreshold = codeNodes
    .map((n) => degree.get(n.id) ?? 0)
    .sort((a, b) => b - a)[Math.min(GOD_TOP_N, codeNodes.length) - 1] ?? Infinity;

  // Community seeds on a Fibonacci sphere — even, deterministic, no clumping.
  const communities = [...new Set(codeNodes.map((n) => n.community))].sort((a, b) => a - b);
  const communitySeed = new Map(communities.map((c, i) => [c, fibonacciSphere(i, communities.length, GALAXY_R)]));

  const pos = new Map<string, Vec3>();
  for (const n of codeNodes) {
    const seed = communitySeed.get(n.community) ?? [0, 0, 0];
    const jitter: Vec3 = [
      (hash01(n.id + 'x') - 0.5) * 2 * CLUSTER_SPREAD,
      (hash01(n.id + 'y') - 0.5) * 2 * CLUSTER_SPREAD,
      (hash01(n.id + 'z') - 0.5) * 2 * CLUSTER_SPREAD,
    ];
    pos.set(n.id, add(seed, jitter));
  }

  // Relaxation: edges pull connected nodes together; a weak pull back toward
  // the node's own community seed stops everything collapsing to the galaxy
  // centroid. Fixed iteration count, no all-pairs repulsion — community
  // seeding already handles global separation.
  // ponytail: 60 fixed iterations, edge-attraction only. If clusters read as
  // mush, raise ITERATIONS before reaching for a real force-directed lib.
  const ATTRACT = 0.04;
  const HOME = 0.02;
  for (let iter = 0; iter < ITERATIONS; iter++) {
    const delta = new Map<string, Vec3>();
    for (const n of codeNodes) delta.set(n.id, [0, 0, 0]);
    for (const e of codeEdges) {
      const ps = pos.get(e.s)!, pt = pos.get(e.t)!;
      const d = sub(pt, ps);
      delta.set(e.s, add(delta.get(e.s)!, d, ATTRACT * e.w));
      delta.set(e.t, add(delta.get(e.t)!, d, -ATTRACT * e.w));
    }
    for (const n of codeNodes) {
      const home = sub(communitySeed.get(n.community)!, pos.get(n.id)!);
      delta.set(n.id, add(delta.get(n.id)!, home, HOME));
    }
    for (const n of codeNodes) pos.set(n.id, add(pos.get(n.id)!, delta.get(n.id)!));
  }

  // Safety clamp: keeps "code nodes stay inside the galaxy" true even if a
  // hub node's attraction accumulates past the community radius.
  for (const n of codeNodes) {
    const p = pos.get(n.id)!;
    const l = len(p);
    if (l > CODE_MAX_R) pos.set(n.id, [p[0] / l * CODE_MAX_R, p[1] / l * CODE_MAX_R, p[2] / l * CODE_MAX_R]);
  }

  const nodes: LaidOutNode[] = codeNodes.map((n) => ({
    id: n.id,
    label: n.label,
    community: n.community,
    degree: degree.get(n.id) ?? 0,
    isGod: (degree.get(n.id) ?? 0) >= godThreshold,
    source_file: n.source_file,
    pos: pos.get(n.id)!,
  }));

  // Agent shell: each agent points toward the centroid of the code nodes it
  // actually links to, so its beam reads as pointing "down" into its own
  // territory rather than landing at an arbitrary shell position.
  const agents: LaidOutAgent[] = agentNodes.map((n, i) => {
    const linked = edges
      .filter((e) => (e.s === n.id && codeIds.has(e.t)) || (e.t === n.id && codeIds.has(e.s)))
      .sort((a, b) => b.w - a.w)
      .slice(0, MAX_BEAMS);
    const beamTargets = linked.map((e) => (e.s === n.id ? e.t : e.s)).filter((id) => pos.has(id));

    // Universal hub files (isGod-level degree, e.g. system/manifest.json)
    // sit at the centre of nearly every agent's link list. Letting them
    // dominate the centroid pulls most agents toward the same direction —
    // exclude them from orientation (they still render as beams) so each
    // agent orients on its more distinctive, actually-territorial links.
    const orientTargets = beamTargets.filter((id) => (degree.get(id) ?? 0) < godThreshold);
    const centroidSource = orientTargets.length > 0 ? orientTargets : beamTargets;

    let dir: Vec3;
    if (centroidSource.length > 0) {
      let centroid: Vec3 = [0, 0, 0];
      for (const id of centroidSource) centroid = add(centroid, pos.get(id)!);
      centroid = [centroid[0] / centroidSource.length, centroid[1] / centroidSource.length, centroid[2] / centroidSource.length];
      dir = len(centroid) > 0.001 ? norm(centroid) : norm(fibonacciSphere(i, agentNodes.length, 1));
    } else {
      dir = norm(fibonacciSphere(i, agentNodes.length, 1));
    }
    // Deterministic tangential nudge so agents that share a target centroid
    // (e.g. two agents on the same file) don't render on top of each other.
    dir = norm(add(dir, [hash01(n.id + 'x') - 0.5, hash01(n.id + 'y') - 0.5, hash01(n.id + 'z') - 0.5], 0.06));

    return {
      id: n.id,
      label: n.label,
      community: n.community,
      degree: degree.get(n.id) ?? 0,
      isGod: false,
      source_file: n.source_file,
      pos: [dir[0] * AGENT_R, dir[1] * AGENT_R, dir[2] * AGENT_R],
      beamTargets,
    };
  });

  return { nodes, agents, edges: codeEdges };
}
