type Vec3 = [number, number, number];
interface FocusNode { id: string; pos: Vec3 }

const DECAY_PER_SEC = 0.6;   // heat half-lifes in ~1.2s
const KERNEL_SIGMA = 3;      // Gaussian spread radius (world units) — the "conv" kernel

export class HeatField {
  private heat = new Map<string, number>();

  deposit(nodeId: string, amount: number) {
    this.heat.set(nodeId, (this.heat.get(nodeId) ?? 0) + amount);
  }

  decay(dtSeconds: number) {
    const k = Math.exp(-DECAY_PER_SEC * dtSeconds);
    for (const [id, h] of this.heat) {
      const nv = h * k;
      if (nv < 1e-4) this.heat.delete(id); else this.heat.set(id, nv);
    }
  }

  /** Gaussian-convolve heat across neighbours, return heat-weighted centroid. */
  focus(nodes: FocusNode[]): { center: Vec3; intensity: number } {
    const byId = new Map(nodes.map(n => [n.id, n]));
    // Spread each node's heat to neighbours via a Gaussian kernel.
    const smeared = new Map<string, number>();
    for (const [id, h] of this.heat) {
      const src = byId.get(id); if (!src) continue;
      for (const n of nodes) {
        const dx = n.pos[0] - src.pos[0], dy = n.pos[1] - src.pos[1], dz = n.pos[2] - src.pos[2];
        const d2 = dx*dx + dy*dy + dz*dz;
        const w = Math.exp(-d2 / (2 * KERNEL_SIGMA * KERNEL_SIGMA));
        smeared.set(n.id, (smeared.get(n.id) ?? 0) + h * w);
      }
    }
    let sx = 0, sy = 0, sz = 0, tot = 0;
    for (const [id, h] of smeared) {
      const n = byId.get(id)!;
      sx += n.pos[0] * h; sy += n.pos[1] * h; sz += n.pos[2] * h; tot += h;
    }
    if (tot < 1e-6) return { center: [0, 0, 0], intensity: 0 };
    return { center: [sx/tot, sy/tot, sz/tot], intensity: Math.min(1, tot) };
  }
}
