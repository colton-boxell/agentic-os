import { useMemo, useRef } from 'react';
import * as THREE from 'three';
import { useFrame, type ThreeEvent } from '@react-three/fiber';
import type { LaidOutAgent, LaidOutNode } from './graphLayout';
import { palette, stateColor } from '../../../theme/tokens';
import { usePulseFeed, type Pulse } from './usePulseFeed';
import { makeGlowPointsMaterial } from './pointShader';

const PULSE_TRAVEL_MS = 900;

export function AgentOrbit({
  agents,
  nodes,
  selectedId,
  onHover,
  onSelect,
}: {
  agents: LaidOutAgent[];
  nodes: LaidOutNode[];
  selectedId: string | null;
  onHover: (agent: LaidOutAgent | null) => void;
  onSelect: (agent: LaidOutAgent) => void;
}) {
  const nodeById = useMemo(() => new Map(nodes.map((n) => [n.id, n.pos])), [nodes]);
  const agentById = useMemo(() => new Map(agents.map((a) => [a.id, a])), [agents]);

  const bodyGeom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(agents.length * 3);
    const color = new Float32Array(agents.length * 3);
    const size = new Float32Array(agents.length);
    const visible = new Float32Array(agents.length);
    const selected = new Float32Array(agents.length);
    const emberColor = new THREE.Color(palette.ember[500]);
    const hasSelection = selectedId != null;
    agents.forEach((a, i) => {
      pos[i * 3] = a.pos[0]; pos[i * 3 + 1] = a.pos[1]; pos[i * 3 + 2] = a.pos[2];
      color[i * 3] = emberColor.r; color[i * 3 + 1] = emberColor.g; color[i * 3 + 2] = emberColor.b;
      size[i] = 1;
      const isSelected = a.id === selectedId;
      selected[i] = isSelected ? 1 : 0;
      const isNeighborOfSelection = hasSelection && !isSelected && a.beamTargets.includes(selectedId!);
      visible[i] = !hasSelection || isSelected || isNeighborOfSelection ? 1 : 0.15;
    });
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('aColor', new THREE.BufferAttribute(color, 3));
    g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
    g.setAttribute('aVisible', new THREE.BufferAttribute(visible, 1));
    g.setAttribute('aSelected', new THREE.BufferAttribute(selected, 1));
    return g;
  }, [agents, selectedId]);

  const bodyMaterial = useMemo(() => makeGlowPointsMaterial(), []);

  const { dimGeom: beamDimGeom, hiGeom: beamHiGeom } = useMemo(() => {
    const dimPts: number[] = [];
    const hiPts: number[] = [];
    for (const a of agents) {
      for (const id of a.beamTargets) {
        const p = nodeById.get(id);
        if (!p) continue;
        const touchesSelection = selectedId != null && (a.id === selectedId || id === selectedId);
        const arr = touchesSelection ? hiPts : dimPts;
        arr.push(a.pos[0], a.pos[1], a.pos[2], p[0], p[1], p[2]);
      }
    }
    const build = (arr: number[]) => {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(arr), 3));
      return g;
    };
    return { dimGeom: build(dimPts), hiGeom: build(hiPts) };
  }, [agents, nodeById, selectedId]);

  const beamDimMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.ember[400],
    transparent: true,
    opacity: selectedId != null ? 0.05 : 0.22,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), [selectedId]);

  const beamHiMaterial = useMemo(() => new THREE.LineBasicMaterial({
    color: palette.ember[400],
    transparent: true,
    opacity: 0.75,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  }), []);

  const pulses = usePulseFeed(agents.map((a) => a.id));

  const handleMove = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (e.index != null) onHover(agents[e.index]);
  };

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.index != null) onSelect(agents[e.index]);
  };

  return (
    <>
      <points
        geometry={bodyGeom}
        material={bodyMaterial}
        onPointerMove={handleMove}
        onPointerOut={() => onHover(null)}
        onClick={handleClick}
      />
      <lineSegments geometry={beamDimGeom} material={beamDimMaterial} />
      <lineSegments geometry={beamHiGeom} material={beamHiMaterial} />
      {pulses.map((p) => (
        <PulseBead key={p.id} pulse={p} agent={agentById.get(p.agentId)} nodeById={nodeById} />
      ))}
    </>
  );
}

function PulseBead({
  pulse,
  agent,
  nodeById,
}: {
  pulse: Pulse;
  agent?: LaidOutAgent;
  nodeById: Map<string, [number, number, number]>;
}) {
  const ref = useRef<THREE.Mesh>(null);
  const target = agent?.beamTargets[0] ? nodeById.get(agent.beamTargets[0]) : undefined;

  useFrame(() => {
    if (!ref.current || !agent || !target) return;
    const t = Math.min(1, (Date.now() - pulse.startedAt) / PULSE_TRAVEL_MS);
    ref.current.position.set(
      agent.pos[0] + (target[0] - agent.pos[0]) * t,
      agent.pos[1] + (target[1] - agent.pos[1]) * t,
      agent.pos[2] + (target[2] - agent.pos[2]) * t,
    );
    ref.current.visible = t < 1;
  });

  if (!agent || !target) return null;
  return (
    <mesh ref={ref}>
      <sphereGeometry args={[0.06, 8, 8]} />
      <meshBasicMaterial color={stateColor[pulse.kind]} />
    </mesh>
  );
}
