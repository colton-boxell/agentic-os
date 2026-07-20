export interface UsageRow { agentId: string; count: number; lastTs: string | null }

const TAU_MS = 7 * 86400_000;  // recency decay τ ≈ 7 days

export function computeWeights(usage: UsageRow[], now: number): Map<string, number> {
  const raw = new Map<string, number>();
  for (const u of usage) {
    const recency = u.lastTs ? Math.exp(-(now - Date.parse(u.lastTs)) / TAU_MS) : 0;
    raw.set(u.agentId, Math.log1p(Math.max(0, u.count)) * recency);
  }
  const max = Math.max(1e-9, ...raw.values());
  const out = new Map<string, number>();
  for (const [k, v] of raw) out.set(k, v / max);
  return out;
}
