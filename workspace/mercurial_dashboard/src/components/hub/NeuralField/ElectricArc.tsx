import { forwardRef, useImperativeHandle, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

const MAX_BOLTS = 12;   // ring-buffer cap → no arc storm
interface Bolt { id: number; pts: THREE.Vector3[]; color: THREE.Color; born: number }
export interface ArcHandle { spawn: (from: [number,number,number], to: [number,number,number], color: string) => void; }

function jitteredPath(a: THREE.Vector3, b: THREE.Vector3, segs = 10): THREE.Vector3[] {
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const p = a.clone().lerp(b, t);
    if (i > 0 && i < segs) { p.x += (Math.random()-0.5)*0.5; p.y += (Math.random()-0.5)*0.5; p.z += (Math.random()-0.5)*0.5; }
    pts.push(p);
  }
  return pts;
}

export const ArcLayer = forwardRef<ArcHandle>(function ArcLayer(_props, ref) {
  const bolts = useRef<Bolt[]>([]);
  const idc = useRef(0);
  const [, force] = useState(0);

  useImperativeHandle(ref, () => ({
    spawn: (from, to, color) => {
      const b: Bolt = { id: idc.current++, pts: jitteredPath(new THREE.Vector3(...from), new THREE.Vector3(...to)), color: new THREE.Color(color), born: performance.now() };
      bolts.current.push(b);
      if (bolts.current.length > MAX_BOLTS) bolts.current.shift();  // ring buffer
      force(n => n + 1);
    },
  }), []);

  useFrame(() => {
    const now = performance.now();
    const before = bolts.current.length;
    bolts.current = bolts.current.filter(b => now - b.born < 600);
    if (bolts.current.length !== before) force(n => n + 1);
  });

  return (
    <group>
      {bolts.current.map(b => {
        const life = Math.max(0, 1 - (performance.now() - b.born) / 600);
        const g = new THREE.BufferGeometry().setFromPoints(b.pts);
        const mat = new THREE.LineBasicMaterial({ color: b.color, transparent: true, opacity: life, blending: THREE.AdditiveBlending, depthWrite: false });
        const obj = new THREE.Line(g, mat);
        return <primitive key={b.id} object={obj} />;
      })}
    </group>
  );
});
