import { memo, useMemo } from 'react';
import * as THREE from 'three';
import type { LaidOutNode } from './layeredLayout';
import type { StreamNetEdge } from './streamNetData';
import { palette } from '../../theme/tokens';

/**
 * Agent-to-agent bus traffic as white line segments. Single tier — the
 * dim/highlight split the old GraphHub/EdgeLines.tsx carried needs selection
 * state, which the streamnet doesn't have yet.
 */
const BusEdges = memo(function BusEdges({
  agents,
  edges,
}: {
  agents: LaidOutNode[];
  edges: StreamNetEdge[];
}) {
  const geometry = useMemo(() => {
    const byId = new Map(agents.map((a) => [a.id, a.pos]));
    const pts: number[] = [];
    for (const e of edges) {
      const a = byId.get(e.from);
      const b = byId.get(e.to);
      if (!a || !b) continue;
      pts.push(a[0], a[1], a[2], b[0], b[1], b[2]);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pts), 3));
    return g;
  }, [agents, edges]);

  const material = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.mercury[100],
    transparent: true,
    opacity: 0.14,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), []);

  return <lineSegments geometry={geometry} material={material} />;
});

export default BusEdges;
