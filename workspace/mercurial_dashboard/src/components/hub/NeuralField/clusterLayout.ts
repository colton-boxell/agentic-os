export interface LaidOutNode {
  id: string;
  kind: 'agent' | 'automation';
  project: string;
  pos: [number, number, number];
  parentId?: string;
}

interface LayoutAgent { id: string; project?: string; hasAutomation?: boolean }

// Deterministic hash → 0..1, so layout is stable across renders/sessions.
function hash01(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
  return ((h >>> 0) % 10000) / 10000;
}

const CLUSTER_RADIUS = 6;   // distance of a cluster centre from Vera
const AGENT_SPREAD = 1.6;   // agent scatter within a cluster
const DOME = 0.35;          // z lift so clusters sit on a shallow dome

export function layout(agents: LayoutAgent[]): LaidOutNode[] {
  const projects = [...new Set(agents.map(a => a.project ?? 'unassigned'))].sort();
  const centres = new Map<string, [number, number, number]>();
  projects.forEach((p, i) => {
    const ang = (i / projects.length) * Math.PI * 2;
    centres.set(p, [Math.cos(ang) * CLUSTER_RADIUS, Math.sin(ang) * CLUSTER_RADIUS, -CLUSTER_RADIUS * DOME]);
  });

  const nodes: LaidOutNode[] = [];
  for (const a of agents) {
    const project = a.project ?? 'unassigned';
    const [cx, cy, cz] = centres.get(project)!;
    const jx = (hash01(a.id + 'x') - 0.5) * 2 * AGENT_SPREAD;
    const jy = (hash01(a.id + 'y') - 0.5) * 2 * AGENT_SPREAD;
    const pos: [number, number, number] = [cx + jx, cy + jy, cz + (hash01(a.id) - 0.5)];
    nodes.push({ id: a.id, kind: 'agent', project, pos });
    if (a.hasAutomation) {
      nodes.push({
        id: `${a.id}:auto`, kind: 'automation', project, parentId: a.id,
        pos: [pos[0] + 0.5, pos[1] - 0.5, pos[2] + 0.2],
      });
    }
  }
  return nodes;
}
