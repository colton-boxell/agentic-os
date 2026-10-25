import { memo, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { useFrame } from '@react-three/fiber';
import { useMercurial } from '../../state/store';
import { stateColor } from '../../theme/tokens';
import type { LayeredLayout } from './pipelineLayout';
import { boltPath, taskState, type Vec3 } from './traceBolts';

/**
 * Directed "electric" tracing: when an agent fires, a jittered bolt runs
 * prev-stage → agent → next-stage along the pipeline spine (the old
 * NeuralField traced radially from Vera; the pre-spine StreamNet traced
 * stream input → agent → stream output).
 *
 * Two activity sources, both already in the store with no second connection
 * opened here:
 *  - `tasks` (log_line/vera.log) — real trigger/pass/alert events, hourly-ish.
 *  - `lastToolCall` (tool_call/events.jsonl) — fires every ~5 min, previously
 *    had no consumer at all (see store.ts's own comment on the field) so the
 *    spine sat visually dead between vera.log bursts. Same bolt rendering,
 *    just a second, denser trigger for it.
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
}

const TraceBolts = memo(function TraceBolts({ layout }: TraceBoltsProps) {
  const tasks = useMercurial((s) => s.tasks);
  const lastToolCall = useMercurial((s) => s.lastToolCall);
  const bolts = useRef<Bolt[]>([]);
  const idc = useRef(0);
  const lastSeenTaskTs = useRef<string | null>(null);
  const lastSeenToolCallTs = useRef<string | null>(null);
  const [, force] = useState(0);

  // Ref so the effects below don't need `layout` in their deps.
  const layoutRef = useRef(layout); layoutRef.current = layout;

  useEffect(() => () => { bolts.current.forEach(disposeBolt); }, []);

  function fireBolt(agentId: string, color: string) {
    const stage = layoutRef.current.agents.find((a) => a.id === agentId)?.stage;
    if (!stage) return; // support-cloud agent (not on the daily chain) — nothing to trace
    const path = boltPath(agentId, stage, layoutRef.current);
    if (!path) return;

    const v = (p: Vec3) => new THREE.Vector3(...p);
    const pts = [...jitteredPath(v(path[0]), v(path[1])), ...jitteredPath(v(path[1]), v(path[2])).slice(1)];
    const geom = new THREE.BufferGeometry().setFromPoints(pts);
    const mat = new THREE.LineBasicMaterial({
      color: new THREE.Color(color),
      transparent: true,
      opacity: 1,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const line = new THREE.Line(geom, mat);
    if (bolts.current.length >= MAX_BOLTS) disposeBolt(bolts.current.shift()!);
    bolts.current.push({ id: idc.current++, born: performance.now(), geom, mat, line });
    force((n) => n + 1);
  }

  useEffect(() => {
    const latest = tasks[tasks.length - 1];
    if (!latest || latest.ts === lastSeenTaskTs.current) return;
    lastSeenTaskTs.current = latest.ts;
    fireBolt(latest.agentId, stateColor[taskState(latest.kind)]);
  }, [tasks]);

  // tool_call events (events.jsonl, ~every 5min) previously had no consumer at
  // all — store.ts's own comment says so. Firing bolts off them too keeps the
  // spine visibly alive between vera.log's hourly-ish task bursts.
  useEffect(() => {
    if (!lastToolCall || lastToolCall.ts === lastSeenToolCallTs.current) return;
    lastSeenToolCallTs.current = lastToolCall.ts;
    fireBolt(lastToolCall.agent, stateColor[lastToolCall.outcome === 'error' ? 'error' : 'acting']);
  }, [lastToolCall]);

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
