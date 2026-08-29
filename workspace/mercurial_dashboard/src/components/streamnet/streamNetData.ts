// Shape mirrors server/streamnet.mjs::buildStreamNet's return value. Each
// field's concrete layout is owned by the task that renders it (Tasks 8-11);
// this task only needs to fetch and hold the payload.
export interface StreamNetResponse {
  inputs: unknown;
  agents: unknown;
  edges: unknown;
  outputs: unknown;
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
