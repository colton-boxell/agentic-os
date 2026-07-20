import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import type { LaidOutNode } from './clusterLayout';

export function NodeField({ nodes, weights }: { nodes: LaidOutNode[]; weights: Map<string, number> }) {
  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(nodes.length * 3);
    nodes.forEach((n, i) => { pos[i*3] = n.pos[0]; pos[i*3+1] = n.pos[1]; pos[i*3+2] = n.pos[2]; });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aWeight', new THREE.BufferAttribute(new Float32Array(nodes.length), 1));
    return g;
  }, [nodes]);

  const ref = useRef<THREE.Points>(null);
  useFrame(() => {
    const attr = geom.getAttribute('aWeight') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    nodes.forEach((n, i) => {
      const target = (n.kind === 'automation' ? 0.5 : 1) * (weights.get(n.id.replace(/:auto$/, '')) ?? 0.05);
      arr[i] += (target - arr[i]) * 0.08;   // spring-ease toward weight
    });
    attr.needsUpdate = true;
  });

  const material = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Color('#5b8cff') } },
    vertexShader: `
      attribute float aWeight; varying float vW;
      void main(){ vW=aWeight;
        vec4 mv=modelViewMatrix*vec4(position,1.0);
        gl_PointSize=(4.0+aWeight*22.0)*(1.0/-mv.z)*40.0;
        gl_Position=projectionMatrix*mv; }`,
    fragmentShader: `
      varying float vW; uniform vec3 uColor;
      void main(){ vec2 d=gl_PointCoord-0.5; float r=length(d);
        float a=smoothstep(0.5,0.0,r)*(0.25+vW*0.75);
        gl_FragColor=vec4(uColor*(0.6+vW),a); }`,
  }), []);

  return <points ref={ref} geometry={geom} material={material} />;
}
