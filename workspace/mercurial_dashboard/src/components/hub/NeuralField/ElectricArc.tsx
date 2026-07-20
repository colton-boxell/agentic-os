import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';

const MAX_BOLTS = 12;   // ring-buffer cap → no arc storm
interface Bolt {
  id: number;
  born: number;
  geom: THREE.BufferGeometry;
  mat: THREE.LineBasicMaterial;
  line: THREE.Line;
}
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

function disposeBolt(b: Bolt) {
  b.geom.dispose();
  b.mat.dispose();
}

export const ArcLayer = forwardRef<ArcHandle>(function ArcLayer(_props, ref) {
  const bolts = useRef<Bolt[]>([]);
  const idc = useRef(0);
  const [, force] = useState(0);

  useEffect(() => () => { bolts.current.forEach(disposeBolt); }, []);

  useImperativeHandle(ref, () => ({
    spawn: (from, to, color) => {
      const geom = new THREE.BufferGeometry().setFromPoints(
        jitteredPath(new THREE.Vector3(...from), new THREE.Vector3(...to))
      );
      const mat = new THREE.LineBasicMaterial({
        color: new THREE.Color(color),
        transparent: true,
        opacity: 1,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const line = new THREE.Line(geom, mat);
      const b: Bolt = { id: idc.current++, born: performance.now(), geom, mat, line };
      if (bolts.current.length >= MAX_BOLTS) {
        disposeBolt(bolts.current.shift()!);  // ring buffer — dispose evicted bolt
      }
      bolts.current.push(b);
      force(n => n + 1);
    },
  }), []);

  useFrame(() => {
    const now = performance.now();
    // Smooth per-frame opacity — no re-render needed for fade
    for (const b of bolts.current) {
      b.mat.opacity = Math.max(0, 1 - (now - b.born) / 600);
    }
    // Remove expired bolts and dispose their GPU resources
    const expired = bolts.current.filter(b => now - b.born >= 600);
    if (expired.length > 0) {
      expired.forEach(disposeBolt);
      bolts.current = bolts.current.filter(b => now - b.born < 600);
      force(n => n + 1);
    }
  });

  return (
    <group>
      {bolts.current.map(b => (
        <primitive key={b.id} object={b.line} />
      ))}
    </group>
  );
});
