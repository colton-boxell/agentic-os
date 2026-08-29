import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import type { Group } from 'three';
import { fetchStreamNet, type StreamNetResponse } from './streamNetData';
import { layeredLayout, divisionColor } from './layeredLayout';
import LayerNodes from './LayerNodes';
import BusEdges from './BusEdges';
import BluePaths from './BluePaths';
import TraceBolts from './TraceBolts';
import FreshnessBadge from './FreshnessBadge';
import { useHeartbeatPhase } from './useHeartbeat';
import { palette } from '../../theme/tokens';

/**
 * Scene-wide heartbeat pulse: one soft breath of the whole group per 5s server
 * beat, applied at group level rather than per-node so nothing in the layout
 * has to know about it.
 */
const PULSE_AMPLITUDE = 0.02;

const PulseGroup = memo(function PulseGroup({ children }: { children: ReactNode }) {
  const phase = useHeartbeatPhase();
  const ref = useRef<Group>(null);
  useFrame(() => {
    if (!ref.current) return;
    const s = 1 + PULSE_AMPLITUDE * Math.sin(phase.current * Math.PI * 2);
    ref.current.scale.setScalar(s);
  });
  return <group ref={ref}>{children}</group>;
});

// Entry point + canvas mount for the neural-net revenue-stream visualization.
// Task 8 renders the layered layout (input streams → agents → output streams)
// plus bus edges; Tasks 9-11 add blue paths, tracing, pulse, and (Task 11)
// the freshness badges overlaid in the corner, outside the Canvas.
const StreamNet = memo(function StreamNet() {
  const [data, setData] = useState<StreamNetResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const layout = useMemo(() => (data ? layeredLayout(data) : null), [data]);
  const allDivisions = useMemo(
    () => [...new Set((layout?.agents ?? []).map((a) => a.division).filter((d): d is string => !!d))].sort(),
    [layout],
  );

  useEffect(() => {
    fetchStreamNet().then(setData).catch((err) => setError(String(err)));
  }, []);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', background: palette.abyss[950], overflow: 'hidden' }}>
      {error && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.ember[400], fontSize: 12 }}>
          Failed to load streamnet: {error}
        </div>
      )}
      {!error && !data && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.mercury[300], fontSize: 12 }}>
          Loading streamnet…
        </div>
      )}
      {layout && (
        <Canvas
          camera={{ position: [0, 3, 22], fov: 50 }}
          gl={{ antialias: true, alpha: true }}
        >
          <OrbitControls
            enableDamping
            dampingFactor={0.08}
            minDistance={8}
            maxDistance={45}
            makeDefault
          />
          <PulseGroup>
          <BusEdges agents={layout.agents} edges={layout.edges} />
          <LayerNodes nodes={layout.inputs} color={palette.ember[500]} />
          <LayerNodes
            nodes={layout.agents}
            color={(n) => (n.division ? divisionColor(n.division, allDivisions) : palette.ember[400])}
            size={0.35}
          />
          <LayerNodes nodes={layout.outputs} color={palette.ember[500]} />
          <BluePaths crm={data!.crm} traffic={data!.traffic} gates={data!.gates} outputs={layout.outputs} />
          <TraceBolts layout={layout} agents={data!.agents} />
          </PulseGroup>
        </Canvas>
      )}
      {data && <FreshnessBadge freshness={data.freshness} />}
    </div>
  );
});

export default StreamNet;
