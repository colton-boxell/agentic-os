import { useMemo } from 'react';
import * as THREE from 'three';
import type { ThreeEvent } from '@react-three/fiber';
import type { LaidOutNode } from './graphLayout';
import { palette } from '../../../theme/tokens';
import { makeGlowPointsMaterial } from './pointShader';

// Communities are ranked (not used raw) so hue spread is even regardless of
// how graphify happened to number them.
function communityColor(rank: number, count: number): THREE.Color {
  const t = count > 1 ? rank / (count - 1) : 0;
  return new THREE.Color(palette.arc[400]).lerp(new THREE.Color(palette.volt[400]), t);
}

export function Constellation({
  nodes,
  selectedId,
  neighborIds,
  onHover,
  onSelect,
}: {
  nodes: LaidOutNode[];
  selectedId: string | null;
  neighborIds: Set<string>;
  onHover: (node: LaidOutNode | null, clientX?: number, clientY?: number) => void;
  onSelect: (node: LaidOutNode) => void;
}) {
  const communities = useMemo(() => [...new Set(nodes.map((n) => n.community))].sort((a, b) => a - b), [nodes]);
  const communityRank = useMemo(() => new Map(communities.map((c, i) => [c, i])), [communities]);

  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(nodes.length * 3);
    const color = new Float32Array(nodes.length * 3);
    const size = new Float32Array(nodes.length);
    const visible = new Float32Array(nodes.length);
    const selected = new Float32Array(nodes.length);
    const hasSelection = selectedId != null;
    nodes.forEach((n, i) => {
      pos[i * 3] = n.pos[0]; pos[i * 3 + 1] = n.pos[1]; pos[i * 3 + 2] = n.pos[2];
      const c = communityColor(communityRank.get(n.community) ?? 0, communities.length);
      color[i * 3] = c.r; color[i * 3 + 1] = c.g; color[i * 3 + 2] = c.b;
      size[i] = n.isGod ? 1 : Math.min(1, 0.25 + n.degree / 40);
      const isSelected = n.id === selectedId;
      selected[i] = isSelected ? 1 : 0;
      visible[i] = !hasSelection || isSelected || neighborIds.has(n.id) ? 1 : 0.15;
    });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aColor', new THREE.BufferAttribute(color, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
    g.setAttribute('aVisible', new THREE.BufferAttribute(visible, 1));
    g.setAttribute('aSelected', new THREE.BufferAttribute(selected, 1));
    return g;
  }, [nodes, communities, communityRank, selectedId, neighborIds]);

  const material = useMemo(() => makeGlowPointsMaterial(), []);

  const handleMove = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (e.index != null) onHover(nodes[e.index], e.nativeEvent.offsetX, e.nativeEvent.offsetY);
  };

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.index != null) onSelect(nodes[e.index]);
  };

  return (
    <points
      geometry={geom}
      material={material}
      onPointerMove={handleMove}
      onPointerOut={() => onHover(null)}
      onClick={handleClick}
    />
  );
}
