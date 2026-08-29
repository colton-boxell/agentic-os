// Shape mirrors server/streamnet.mjs::buildStreamNet's return value. Each
// field's concrete layout is owned by the task that renders it (Tasks 8-11);
// this task only needs to fetch and hold the payload.
/** buildInputs/buildOutputs rows: one per ledger.py revenue stream. */
export interface StreamNetStream {
  id: string;
  net: number | null;
  active?: boolean;
}

/** server/manifest.mjs::projectManifestAgent + tools/weight. */
export interface StreamNetAgent {
  id: string;
  name: string;
  stream: string;
  division: string;
  reportsTo?: string | null;
  status?: string;
  weight?: number;
}

/**
 * Bus {from,to} pair counts (kind: 'bus') or org-tree reportsTo links
 * (kind: 'structural', no count — presence is the signal), joined against
 * the manifest.
 */
export interface StreamNetEdge {
  from: string;
  to: string;
  count?: number;
  kind: 'structural' | 'bus';
}

export interface StreamNetResponse {
  inputs: StreamNetStream[];
  agents: StreamNetAgent[];
  edges: StreamNetEdge[];
  outputs: StreamNetStream[];
  crm: unknown;
  traffic: unknown;
  gates: unknown;
  rules: unknown;
  freshness: unknown;
}

export async function fetchStreamNet(): Promise<StreamNetResponse> {
  const res = await fetch('/api/streamnet');
  if (!res.ok) throw new Error(`streamnet fetch failed: ${res.status}`);
  return res.json();
}
