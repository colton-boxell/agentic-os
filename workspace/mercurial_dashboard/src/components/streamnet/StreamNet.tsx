import { memo, useEffect, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { fetchStreamNet, type StreamNetResponse } from './streamNetData';
import { palette } from '../../theme/tokens';

// Entry point + canvas mount for the neural-net revenue-stream visualization.
// Tasks 8-11 add the actual layers (layout, nodes, edges, blue paths, tracing,
// pulse, freshness badges) into the empty <Canvas> below.
const StreamNet = memo(function StreamNet() {
  const [data, setData] = useState<StreamNetResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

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
      {data && (
        <Canvas
          camera={{ position: [0, 2, 10], fov: 55 }}
          gl={{ antialias: true, alpha: true }}
        />
      )}
    </div>
  );
});

export default StreamNet;
