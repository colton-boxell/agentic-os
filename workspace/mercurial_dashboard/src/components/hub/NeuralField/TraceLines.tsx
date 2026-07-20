import { useMemo } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { LaidOutNode } from './clusterLayout';

export function TraceLines({ nodes, weights }: { nodes: LaidOutNode[]; weights: Map<string, number> }) {
  const byId = useMemo(() => new Map(nodes.map(n => [n.id, n])), [nodes]);
  const segments = useMemo(() => {
    const segs: { id: string; a: [number,number,number]; b: [number,number,number] }[] = [];
    for (const n of nodes) {
      if (n.kind === 'agent') segs.push({ id: n.id, a: [0,0,0], b: n.pos });
      else if (n.parentId && byId.get(n.parentId)) segs.push({ id: n.id, a: byId.get(n.parentId)!.pos, b: n.pos });
    }
    return segs;
  }, [nodes, byId]);

  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(segments.length * 6);
    segments.forEach((s, i) => { pos.set([...s.a, ...s.b], i*6); });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aWeight', new THREE.BufferAttribute(new Float32Array(segments.length * 2), 1));
    return g;
  }, [segments]);

  useFrame(() => {
    const attr = geom.getAttribute('aWeight') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    segments.forEach((s, i) => {
      const target = weights.get(s.id.replace(/:auto$/, '')) ?? 0.05;
      arr[i*2]   += (target - arr[i*2]) * 0.06;
      arr[i*2+1]  = arr[i*2];
    });
    attr.needsUpdate = true;
  });

  const material = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color('#5b8cff') } },
    vertexShader: `attribute float aWeight; varying float vW;
      void main(){ vW=aWeight; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);} `,
    fragmentShader: `varying float vW; uniform vec3 uColor;
      void main(){ gl_FragColor=vec4(uColor*(0.5+vW),0.08+vW*0.6); }`,
  }), []);

  return <lineSegments geometry={geom} material={material} />;
}
