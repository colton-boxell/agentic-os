import { useMemo, useRef, useEffect } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { EffectComposer, Bloom } from '@react-three/postprocessing';
import * as THREE from 'three';
import { useMercurial } from '../../../state/store';
import { layout } from './clusterLayout';
import { useUsageWeights } from './useUsageWeights';
import { HeatField } from './mindsEyeFocus';
import { NodeField } from './NodeField';
import { TraceLines } from './TraceLines';
import { IrisCore } from './IrisCore';
import { ArcLayer, type ArcHandle } from './ElectricArc';

function Scene() {
  const agents = useMercurial((s) => s.agents);
  const tasks = useMercurial((s) => s.tasks);           // ring buffer of TaskEvents (log_line)
  const nodes = useMemo(() => layout(agents.map(a => ({ id: a.id, project: a.project, hasAutomation: a.hasAutomation }))), [agents]);
  const weights = useUsageWeights();

  const heat = useRef(new HeatField());
  const focusRef = useRef(new THREE.Vector3());
  const intensityRef = useRef(0);
  const arc = useRef<ArcHandle>(null);
  const lastTaskTs = useRef<string | null>(null);
  const nodeById = useMemo(() => new Map(nodes.map(n => [n.id, n])), [nodes]);

  // New log_line events → deposit heat + spawn a bolt from Vera to that node.
  useEffect(() => {
    const latest = tasks[tasks.length - 1];
    if (!latest || latest.ts === lastTaskTs.current) return;
    lastTaskTs.current = latest.ts;
    heat.current.deposit(latest.agentId, 1);
    const n = nodeById.get(latest.agentId);
    if (n && arc.current) {
      const color = latest.kind === 'alert' ? '#ffb020' : latest.kind === 'trigger' ? '#5b8cff' : '#00e5c0';
      arc.current.spawn([0,0,0], n.pos, color);
    }
  }, [tasks, nodeById]);

  useFrame((_s, dt) => {
    heat.current.decay(dt);
    const { center, intensity } = heat.current.focus(nodes.map(n => ({ id: n.id, pos: n.pos })));
    focusRef.current.lerp(new THREE.Vector3(...center), 0.1);
    intensityRef.current = intensity;
  });

  return (
    <>
      <TraceLines nodes={nodes} weights={weights} />
      <NodeField nodes={nodes} weights={weights} />
      <IrisCore focusRef={focusRef} intensityRef={intensityRef} />
      <ArcLayer ref={arc} />
    </>
  );
}

export default function NeuralField() {
  return (
    <div className="relative h-[420px] w-full">
      <Canvas camera={{ position: [0, 0, 14], fov: 50 }} gl={{ antialias: true, alpha: true }}>
        <Scene />
        <EffectComposer>
          <Bloom intensity={1.4} luminanceThreshold={0.1} luminanceSmoothing={0.9} mipmapBlur />
        </EffectComposer>
      </Canvas>
    </div>
  );
}
