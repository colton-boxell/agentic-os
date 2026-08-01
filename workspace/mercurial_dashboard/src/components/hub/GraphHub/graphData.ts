import type { GraphNode, RawEdge } from './graphLayout';

export interface GraphResponse {
  nodes: GraphNode[];
  edges: RawEdge[];
  builtAtCommit: string | null;
  generatedAt: string;
}

export async function fetchGraph(): Promise<GraphResponse> {
  const res = await fetch('/api/graph');
  if (!res.ok) throw new Error(`graph fetch failed: ${res.status}`);
  return res.json();
}
