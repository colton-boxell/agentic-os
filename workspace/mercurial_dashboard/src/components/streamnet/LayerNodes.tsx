import { memo, useMemo } from 'react';
import * as THREE from 'three';
import type { LaidOutNode } from './pipelineLayout';
import { makeGlowPointsMaterial } from './pointShader';

/**
 * One layer of the streamnet as glow points. Selection/highlight state isn't
 * wired yet, so every vertex ships aVisible=1 / aSelected=0 — the shader's
 * documented "pre-selection look" defaults.
 */
const LayerNodes = memo(function LayerNodes({
  nodes,
  color,
  size = 0.5,
}: {
  nodes: LaidOutNode[];
  color: string | ((node: LaidOutNode) => string);
  size?: number;
}) {
  const geometry = useMemo(() => {
    const colorFor: (node: LaidOutNode) => string = typeof color === 'string' ? () => color : color;
    const pos = new Float32Array(nodes.length * 3);
    const col = new Float32Array(nodes.length * 3);
    const sizes = new Float32Array(nodes.length);
    const visible = new Float32Array(nodes.length);
    const selected = new Float32Array(nodes.length);
    nodes.forEach((n, i) => {
      pos.set(n.pos, i * 3);
      const rgb = new THREE.Color(colorFor(n));
      col.set([rgb.r, rgb.g, rgb.b], i * 3);
      sizes[i] = size;
      visible[i] = 1;
      selected[i] = 0;
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1));
    g.setAttribute('aVisible', new THREE.BufferAttribute(visible, 1));
    g.setAttribute('aSelected', new THREE.BufferAttribute(selected, 1));
    return g;
  }, [nodes, color, size]);

  const material = useMemo(() => makeGlowPointsMaterial(), []);

  return <points geometry={geometry} material={material} />;
});

export default LayerNodes;
