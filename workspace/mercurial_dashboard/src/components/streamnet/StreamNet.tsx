import { memo, useEffect, useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { fetchStreamNet, type StreamNetResponse } from './streamNetData';
import { layeredLayout } from './layeredLayout';
import LayerNodes from './LayerNodes';
import BusEdges from './BusEdges';
import BluePaths from './BluePaths';
import { palette } from '../../theme/tokens';

// Entry point + canvas mount for the neural-net revenue-stream visualization.
// Task 8 renders the layered layout (input streams → agents → output streams)
// plus bus edges; Tasks 9-11 add blue paths, tracing, pulse, freshness badges.
const StreamNet = memo(function StreamNet() {
  const [data, setData] = useState<StreamNetResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const layout = useMemo(() => (data ? layeredLayout(data) : null), [data]);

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
          camera={{ position: [0, 2, 10], fov: 55 }}
          gl={{ antialias: true, alpha: true }}
        >
          <BusEdges agents={layout.agents} edges={layout.edges} />
          <LayerNodes nodes={layout.inputs} color={palette.ember[500]} />
          <LayerNodes nodes={layout.agents} color={palette.ember[400]} size={0.35} />
          <LayerNodes nodes={layout.outputs} color={palette.ember[500]} />
          <BluePaths crm={data!.crm} traffic={data!.traffic} gates={data!.gates} outputs={layout.outputs} />
        </Canvas>
      )}
    </div>
  );
});

export default StreamNet;
