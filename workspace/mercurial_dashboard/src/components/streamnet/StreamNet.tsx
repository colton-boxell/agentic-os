import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { EffectComposer, Bloom } from '@react-three/postprocessing';
import type { Group } from 'three';
import { fetchStreamNet, fetchPipeline, type StreamNetResponse, type PipelineResponse } from './streamNetData';
import { pipelineLayout, divisionColor } from './pipelineLayout';
import LayerNodes from './LayerNodes';
import BusEdges from './BusEdges';
import BluePaths from './BluePaths';
import TraceBolts from './TraceBolts';
import FreshnessBadge from './FreshnessBadge';
import Spine from './Spine';
import HubHud from './HubHud';
import { useHeartbeatPhase } from './useHeartbeat';
import { palette } from '../../theme/tokens';

/**
 * Scene-wide heartbeat pulse: one soft breath of the whole group per 5s server
 * beat, applied at group level rather than per-node so nothing in the layout
 * has to know about it.
 */
const PULSE_AMPLITUDE = 0.02;
const POLL_MS = 30_000;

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

// Entry point + canvas mount for the pipeline-spine hub visualization: the
// real daily chain (feeds -> ren -> orion -> editor -> brief -> approve ->
// publish -> views -> revenue) as a spine, agents docked under the stage
// they own, every other agent in a dimmed support cloud below. Replaced the
// stream-column StreamNet layout (see PATTERNS.md's prior StreamNet section
// and this task's plan) because 23 of 26 manifest agents were tagged
// `stream: platform`, leaving 2 of 5 stream columns empty.
const StreamNet = memo(function StreamNet() {
  const [streamnet, setStreamnet] = useState<StreamNetResponse | null>(null);
  const [pipeline, setPipeline] = useState<PipelineResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedStageId, setSelectedStageId] = useState<string | null>(null);

  const layout = useMemo(
    () => (streamnet && pipeline ? pipelineLayout(streamnet, pipeline) : null),
    [streamnet, pipeline],
  );
  const allDivisions = useMemo(
    () => [...new Set((layout?.agents ?? []).map((a) => a.division).filter((d): d is string => !!d))].sort(),
    [layout],
  );

  useEffect(() => {
    let cancelled = false;
    const poll = () => {
      Promise.all([fetchStreamNet(), fetchPipeline()])
        .then(([sn, pl]) => { if (!cancelled) { setStreamnet(sn); setPipeline(pl); } })
        .catch((err) => { if (!cancelled) setError(String(err)); });
    };
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', background: palette.abyss[950], overflow: 'hidden' }}>
      {error && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.ember[400], fontSize: 12 }}>
          Failed to load pipeline: {error}
        </div>
      )}
      {!error && !layout && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.mercury[300], fontSize: 12 }}>
          Loading pipeline…
        </div>
      )}
      {layout && pipeline && (
        <Canvas
          camera={{ position: [0, 4, 26], fov: 50 }}
          gl={{ antialias: true, alpha: true }}
          onPointerMissed={() => setSelectedStageId(null)}
        >
          <OrbitControls
            enableDamping
            dampingFactor={0.08}
            minDistance={8}
            maxDistance={50}
            makeDefault
          />
          <PulseGroup>
            <BusEdges agents={layout.agents} edges={layout.edges} />
            <Spine
              stages={layout.stages}
              stageStatus={pipeline.stages}
              selectedStageId={selectedStageId}
              onSelectStage={setSelectedStageId}
            />
            <LayerNodes
              nodes={layout.agents}
              color={(n) => (n.division ? divisionColor(n.division, allDivisions) : palette.ember[400])}
              size={0.32}
            />
            <BluePaths crm={streamnet!.crm} traffic={streamnet!.traffic} gates={streamnet!.gates} outputs={layout.outputs} />
            <TraceBolts layout={layout} />
          </PulseGroup>
          <EffectComposer>
            <Bloom intensity={0.5} luminanceThreshold={0.2} luminanceSmoothing={0.9} mipmapBlur />
          </EffectComposer>
        </Canvas>
      )}
      {streamnet && <FreshnessBadge freshness={streamnet.freshness} />}
      {pipeline && streamnet && (
        <HubHud pipeline={pipeline} selectedStageId={selectedStageId} streamnet={streamnet} />
      )}
    </div>
  );
});

export default StreamNet;
