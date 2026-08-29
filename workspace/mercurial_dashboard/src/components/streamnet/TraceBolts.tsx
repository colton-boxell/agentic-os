import { memo, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useMercurial } from '../../state/store';
import { stateColor } from '../../theme/tokens';
import type { LayeredLayout } from './layeredLayout';
import type { StreamNetAgent } from './streamNetData';
import { boltPath, taskState, type Vec3 } from './traceBolts';

/**
 * Directed "electric" tracing: when an agent fires, a jittered bolt runs
 * input stream → agent → output stream, i.e. through all three layers of the
 * layered layout (the old NeuralField traced radially from Vera instead).
 *
 * Activity is read off the same `tasks` ring buffer the rest of the dashboard
 * uses — fed by the app's single /events EventSource, no second connection.
 */

const MAX_BOLTS = 12;   // ring-buffer cap → no arc storm
const FADE_MS = 600;

interface Bolt {
  id: number;
  born: number;
  geom: THREE.BufferGeometry;
  mat: THREE.LineBasicMaterial;
  line: THREE.Line;
}

/** 10-segment lerp with per-segment jitter (recovered from NeuralField/ElectricArc). */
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

interface TraceBoltsProps {
  layout: LayeredLayout;
  /** Raw payload agents — the layout drops `stream`, and we need it to pick endpoints. */
  agents: StreamNetAgent[];
}

const TraceBolts = memo(function TraceBolts({ layout, agents }: TraceBoltsProps) {
  const tasks = useMercurial((s) => s.tasks);
  const bolts = useRef<Bolt[]>([]);
  const idc = useRef(0);
  const lastSeenTs = useRef<string | null>(null);
  const [, force] = useState(0);

  // Refs so the task effect doesn't need layout/agents in its deps.
  const layoutRef = useRef(layout); layoutRef.current = layout;
  const agentsRef = useRef(agents); agentsRef.current = agents;

  useEffect(() => () => { bolts.current.forEach(disposeBolt); }, []);

  useEffect(() => {
    const latest = tasks[tasks.length - 1];
    if (!latest || latest.ts === lastSeenTs.current) return;
    lastSeenTs.current = latest.ts;

    const stream = agentsRef.current.find((a) => a.id === latest.agentId)?.stream;
    if (!stream) return;
    const path = boltPath(latest.agentId, stream, layoutRef.current);
    if (!path) return;

    const v = (p: Vec3) => new THREE.Vector3(...p);
    const pts = [...jitteredPath(v(path[0]), v(path[1])), ...jitteredPath(v(path[1]), v(path[2])).slice(1)];
    const geom = new THREE.BufferGeometry().setFromPoints(pts);
    const mat = new THREE.LineBasicMaterial({
      color: new THREE.Color(stateColor[taskState(latest.kind)]),
      transparent: true,
      opacity: 1,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const line = new THREE.Line(geom, mat);
    if (bolts.current.length >= MAX_BOLTS) disposeBolt(bolts.current.shift()!);
    bolts.current.push({ id: idc.current++, born: performance.now(), geom, mat, line });
    force((n) => n + 1);
  }, [tasks]);

  useFrame(() => {
    const now = performance.now();
    // Smooth per-frame opacity — no re-render needed for the fade.
    for (const b of bolts.current) b.mat.opacity = Math.max(0, 1 - (now - b.born) / FADE_MS);
    const expired = bolts.current.filter((b) => now - b.born >= FADE_MS);
    if (expired.length > 0) {
      expired.forEach(disposeBolt);
      bolts.current = bolts.current.filter((b) => now - b.born < FADE_MS);
      force((n) => n + 1);
    }
  });

  return (
    <group>
      {bolts.current.map((b) => (
        <primitive key={b.id} object={b.line} />
      ))}
    </group>
  );
});

export default TraceBolts;
