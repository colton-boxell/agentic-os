import { memo, useMemo } from 'react';
import * as THREE from 'three';
import type { LaidOutNode } from './pipelineLayout';
import type { StreamNetEdge } from './streamNetData';
import { palette } from '../../theme/tokens';

/**
 * Two-tier edge rendering: dim always-on structural (org-tree reportsTo)
 * skeleton underneath, bright live-traffic bus edges on top. Two
 * geometry/material pairs, split by `kind` — mirrors the dim/highlight
 * split the old GraphHub/EdgeLines.tsx used for selection state, but split
 * by edge kind instead.
 */
const BusEdges = memo(function BusEdges({
  agents,
  edges,
}: {
  agents: LaidOutNode[];
  edges: StreamNetEdge[];
}) {
  const { structuralGeom, busGeom } = useMemo(() => {
    const byId = new Map(agents.map((a) => [a.id, a.pos]));
    const structuralPts: number[] = [];
    const busPts: number[] = [];
    for (const e of edges) {
      const a = byId.get(e.from);
      const b = byId.get(e.to);
      if (!a || !b) continue;
      const pts = e.kind === 'structural' ? structuralPts : busPts;
      pts.push(a[0], a[1], a[2], b[0], b[1], b[2]);
    }
    const build = (arr: number[]) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(arr), 3));
      return g;
    };
    return { structuralGeom: build(structuralPts), busGeom: build(busPts) };
  }, [agents, edges]);

  const structuralMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.mercury[500],
    transparent: true,
    opacity: 0.12,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), []);

  const busMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.mercury[100],
    transparent: true,
    opacity: 0.35,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), []);

  return (
    <>
      <lineSegments geometry={structuralGeom} material={structuralMaterial} />
      <lineSegments geometry={busGeom} material={busMaterial} />
    </>
  );
});

export default BusEdges;
