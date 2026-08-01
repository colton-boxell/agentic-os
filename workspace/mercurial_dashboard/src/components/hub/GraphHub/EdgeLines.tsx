import { useMemo } from 'react';
import * as THREE from 'three';
import type { LaidOutNode, Edge } from './graphLayout';
import { palette } from '../../../theme/tokens';

export function EdgeLines({ nodes, edges, selectedId }: { nodes: LaidOutNode[]; edges: Edge[]; selectedId: string | null }) {
  const byId = useMemo(() => new Map(nodes.map((n) => [n.id, n.pos])), [nodes]);

  const { dimGeom, hiGeom } = useMemo(() => {
    const dimPts: number[] = [];
    const hiPts: number[] = [];
    for (const e of edges) {
      const a = byId.get(e.s), b = byId.get(e.t);
      if (!a || !b) continue;
      const touchesSelection = selectedId != null && (e.s === selectedId || e.t === selectedId);
      const arr = touchesSelection ? hiPts : dimPts;
      arr.push(a[0], a[1], a[2], b[0], b[1], b[2]);
    }
    const build = (arr: number[]) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(arr), 3));
      return g;
    };
    return { dimGeom: build(dimPts), hiGeom: build(hiPts) };
  }, [byId, edges, selectedId]);

  const dimMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.mercury[500],
    transparent: true,
    opacity: selectedId != null ? 0.03 : 0.12,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), [selectedId]);

  const hiMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.arc[400],
    transparent: true,
    opacity: 0.6,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), []);

  return (
    <>
      <lineSegments geometry={dimGeom} material={dimMaterial} />
      <lineSegments geometry={hiGeom} material={hiMaterial} />
    </>
  );
}
