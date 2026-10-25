import { memo, useMemo, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import * as THREE from 'three';
import type { LaidOutNode } from './pipelineLayout';
import type { PipelineStage } from './streamNetData';
import { palette, stateColor } from '../../theme/tokens';

const MARKER_MIN_R = 0.28;
const MARKER_MAX_R = 0.55;
const PULSE_COUNT = 3; // ambient dots in flight at once, evenly phase-spaced
const PULSE_PERIOD_S = 4.5;

function radiusFor(count: number, max: number): number {
  if (max <= 0) return MARKER_MIN_R;
  return MARKER_MIN_R + (MARKER_MAX_R - MARKER_MIN_R) * Math.sqrt(Math.min(count, max) / max);
}

/** A dot that loops along the whole spine polyline, phase-offset per index —
 *  keeps the scene visibly alive between the daily 06:00-07:20 MT burst that
 *  TraceBolts' real events fire during. Purely decorative, no data behind it. */
const AmbientPulse = memo(function AmbientPulse({ points, phaseOffset }: { points: THREE.Vector3[]; phaseOffset: number }) {
  const ref = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    if (!ref.current || points.length < 2) return;
    const t = ((clock.elapsedTime / PULSE_PERIOD_S) + phaseOffset) % 1;
    const segs = points.length - 1;
    const scaled = t * segs;
    const i = Math.min(Math.floor(scaled), segs - 1);
    const f = scaled - i;
    ref.current.position.lerpVectors(points[i], points[i + 1], f);
  });
  return (
    <mesh ref={ref}>
      <sphereGeometry args={[0.09, 8, 8]} />
      <meshBasicMaterial color={palette.mercury[100]} transparent opacity={0.6} />
    </mesh>
  );
});

interface StageMarkerProps {
  node: LaidOutNode;
  stage: PipelineStage;
  radius: number;
  selected: boolean;
  onSelect: (id: string | null) => void;
}

const StageMarker = memo(function StageMarker({ node, stage, radius, selected, onSelect }: StageMarkerProps) {
  const [hovered, setHovered] = useState(false);
  const color = stage.ok ? stateColor.idle : stateColor.sensing;
  const scale = selected || hovered ? 1.35 : 1;

  return (
    <group position={node.pos}>
      <mesh
        scale={scale}
        onPointerOver={(e) => { e.stopPropagation(); setHovered(true); document.body.style.cursor = 'pointer'; }}
        onPointerOut={(e) => { e.stopPropagation(); setHovered(false); document.body.style.cursor = 'auto'; }}
        onClick={(e) => { e.stopPropagation(); onSelect(selected ? null : stage.id); }}
      >
        <sphereGeometry args={[radius, 20, 20]} />
        <meshBasicMaterial color={color} transparent opacity={stage.ok ? 0.9 : 0.35} />
      </mesh>
      <Html position={[0, -radius - 0.35, 0]} center style={{ pointerEvents: 'none' }}>
        <div
          style={{
            color: stage.ok ? palette.mercury[100] : palette.mercury[500],
            fontSize: 10,
            fontFamily: 'ui-monospace, monospace',
            whiteSpace: 'nowrap',
            textAlign: 'center',
            textShadow: '0 1px 3px rgba(0,0,0,0.8)',
          }}
        >
          {stage.label}
          {stage.ok && stage.count > 0 && <div style={{ opacity: 0.7 }}>{stage.count}</div>}
        </div>
      </Html>
    </group>
  );
});

/**
 * The pipeline spine itself: 9 stage markers (feeds → revenue) joined by a
 * connecting line, sized by today's count, coloured by whether the stage has
 * fired today. Replaces layeredLayout's stream-column backbone.
 */
const Spine = memo(function Spine({
  stages,
  stageStatus,
  selectedStageId,
  onSelectStage,
}: {
  stages: LaidOutNode[];
  stageStatus: PipelineStage[];
  selectedStageId: string | null;
  onSelectStage: (id: string | null) => void;
}) {
  const byId = useMemo(() => new Map<string, PipelineStage>(stageStatus.map((s) => [s.id, s])), [stageStatus]);
  const maxCount = Math.max(1, ...stageStatus.map((s) => s.count));
  const points = useMemo(() => stages.map((s) => new THREE.Vector3(...s.pos)), [stages]);

  // <line> (lowercase) as an R3F JSX intrinsic collides with the DOM SVG
  // <line> element's TS types — build the THREE.Line imperatively and mount
  // it via <primitive>, the same escape hatch TraceBolts.tsx uses.
  const spineLine = useMemo(() => {
    const geom = new THREE.BufferGeometry().setFromPoints(points);
    const mat = new THREE.LineBasicMaterial({ color: palette.mercury[500], transparent: true, opacity: 0.3 });
    return new THREE.Line(geom, mat);
  }, [points]);

  return (
    <group>
      <primitive object={spineLine} />
      {Array.from({ length: PULSE_COUNT }, (_, i) => (
        <AmbientPulse key={i} points={points} phaseOffset={i / PULSE_COUNT} />
      ))}
      {stages.map((node) => {
        const stage = byId.get(node.id);
        if (!stage) return null;
        return (
          <StageMarker
            key={node.id}
            node={node}
            stage={stage}
            radius={radiusFor(stage.count, maxCount)}
            selected={selectedStageId === stage.id}
            onSelect={onSelectStage}
          />
        );
      })}
    </group>
  );
});

export default Spine;
