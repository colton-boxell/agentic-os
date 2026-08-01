import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { EffectComposer, Bloom } from '@react-three/postprocessing';
import * as THREE from 'three';
import { fetchGraph } from './graphData';
import { graphLayout, AGENT_R, type LaidOutNode, type LaidOutAgent, type GraphLayoutResult } from './graphLayout';
import { Constellation } from './Constellation';
import { EdgeLines } from './EdgeLines';
import { AgentOrbit } from './AgentOrbit';
import { palette } from '../../../theme/tokens';

// Default framing is picked so the whole agent shell (radius AGENT_R, the
// widest thing in the scene) fits inside the vertical FOV with margin —
// asin(AGENT_R / distance) must stay comfortably under half the 55° FOV.
const FAR_DIST = AGENT_R * 3.0;
const DEFAULT_POS = new THREE.Vector3(0, 2, FAR_DIST);
const DEFAULT_LOOK = new THREE.Vector3(0, 0, 0);
const ROTATE_SPEED = 0.03; // rad/s — slow drift, ~3.5 minutes per revolution

function CameraRig({ reducedMotion, focusPos }: { reducedMotion: boolean; focusPos: [number, number, number] | null }) {
  const { camera } = useThree();
  const look = useMemo(() => new THREE.Vector3(), []);

  useFrame(() => {
    const damp = reducedMotion ? 1 : 0.08;

    if (focusPos) {
      // Stand off from the node along its own radial line from the galaxy
      // centre, so both core nodes and shell agents get a sane vantage point.
      const p = new THREE.Vector3(...focusPos);
      const dir = p.lengthSq() > 1e-6 ? p.clone().normalize() : new THREE.Vector3(0, 0, 1);
      const camTarget = p.clone().add(dir.multiplyScalar(2.2));
      camera.position.lerp(camTarget, damp);
      look.lerp(p, damp);
      camera.lookAt(look);
      return;
    }

    camera.position.lerp(DEFAULT_POS, damp);
    look.lerp(DEFAULT_LOOK, damp);
    camera.lookAt(look);
    if (!reducedMotion) {
      // Slow ambient drift so the default framing never looks frozen.
      camera.position.x += Math.sin(Date.now() * 0.00005) * 0.02;
    }
  });

  return null;
}

// Slow ambient spin so the constellation never looks frozen. Paused while a
// node is selected — focusPos is a static pre-rotation position, so letting
// the group keep spinning under an active camera focus would drift the
// selected node away from where the camera is actually looking.
function RotatingGroup({ paused, children }: { paused: boolean; children: ReactNode }) {
  const ref = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (!paused && ref.current) ref.current.rotation.y += ROTATE_SPEED * dt;
  });
  return <group ref={ref}>{children}</group>;
}

function Scene({ graph, reducedMotion, selectedId, neighborIds, focusPos, onHoverNode, onHoverAgent, onSelect }: {
  graph: GraphLayoutResult;
  reducedMotion: boolean;
  selectedId: string | null;
  neighborIds: Set<string>;
  focusPos: [number, number, number] | null;
  onHoverNode: (n: LaidOutNode | null, x?: number, y?: number) => void;
  onHoverAgent: (a: LaidOutAgent | null) => void;
  onSelect: (id: string) => void;
}) {
  return (
    <>
      <CameraRig reducedMotion={reducedMotion} focusPos={focusPos} />
      <RotatingGroup paused={reducedMotion || selectedId != null}>
        <EdgeLines nodes={graph.nodes} edges={graph.edges} selectedId={selectedId} />
        <Constellation nodes={graph.nodes} selectedId={selectedId} neighborIds={neighborIds} onHover={onHoverNode} onSelect={(n) => onSelect(n.id)} />
        <AgentOrbit agents={graph.agents} nodes={graph.nodes} selectedId={selectedId} onHover={onHoverAgent} onSelect={(a) => onSelect(a.id)} />
      </RotatingGroup>
    </>
  );
}

export default function GraphHub() {
  const [graphResp, setGraphResp] = useState<Awaited<ReturnType<typeof fetchGraph>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hoverNode, setHoverNode] = useState<LaidOutNode | null>(null);
  const [hoverAgent, setHoverAgent] = useState<LaidOutAgent | null>(null);
  const [cursor, setCursor] = useState({ x: 0, y: 0 });
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const reducedMotion = useMemo(
    () => window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    [],
  );

  useEffect(() => {
    fetchGraph().then(setGraphResp).catch((err) => setError(String(err)));
  }, []);

  const graph = useMemo(
    () => (graphResp ? graphLayout(graphResp.nodes, graphResp.edges) : null),
    [graphResp],
  );

  // Unified lookup + adjacency across both layers, so clicking a code node
  // surfaces the agents that touch it and vice versa — "walk the graph" by
  // clicking through connections regardless of which layer you're in.
  const entryById = useMemo(() => {
    const m = new Map<string, LaidOutNode | LaidOutAgent>();
    if (!graph) return m;
    for (const n of graph.nodes) m.set(n.id, n);
    for (const a of graph.agents) m.set(a.id, a);
    return m;
  }, [graph]);

  const neighborIndex = useMemo(() => {
    const idx = new Map<string, Set<string>>();
    if (!graph) return idx;
    const link = (a: string, b: string) => {
      if (!idx.has(a)) idx.set(a, new Set());
      if (!idx.has(b)) idx.set(b, new Set());
      idx.get(a)!.add(b);
      idx.get(b)!.add(a);
    };
    for (const e of graph.edges) link(e.s, e.t);
    for (const a of graph.agents) for (const t of a.beamTargets) link(a.id, t);
    return idx;
  }, [graph]);

  const neighborIds = selectedId ? (neighborIndex.get(selectedId) ?? new Set<string>()) : new Set<string>();
  const selected = selectedId ? entryById.get(selectedId) ?? null : null;
  const selectedIsAgent = selected ? 'beamTargets' in selected : false;
  const agentProperties = useMemo(
    () => (selectedIsAgent ? graphResp?.nodes.find((n) => n.id === selectedId)?.properties ?? null : null),
    [selectedIsAgent, graphResp, selectedId],
  );
  const focusPos: [number, number, number] | null = selected ? selected.pos : null;
  const hovered = hoverNode ?? hoverAgent;

  const neighborList = useMemo(() => {
    if (!selectedId) return [];
    return [...neighborIds]
      .map((id) => entryById.get(id))
      .filter((n): n is LaidOutNode | LaidOutAgent => !!n)
      .sort((a, b) => b.degree - a.degree)
      .slice(0, 30);
  }, [selectedId, neighborIds, entryById]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%', background: palette.abyss[950], overflow: 'hidden' }}>
      {error && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.ember[400], fontSize: 12 }}>
          Failed to load graph: {error}
        </div>
      )}
      {!error && !graph && (
        <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', color: palette.mercury[300], fontSize: 12 }}>
          Loading graphify constellation…
        </div>
      )}
      {graph && (
        <Canvas
          camera={{ position: [0, 2, FAR_DIST], fov: 55 }}
          gl={{ antialias: true, alpha: true }}
          onCreated={({ raycaster }) => { raycaster.params.Points!.threshold = 0.25; }}
          onPointerMissed={() => setSelectedId(null)}
        >
          <Scene
            graph={graph}
            reducedMotion={reducedMotion}
            selectedId={selectedId}
            neighborIds={neighborIds}
            focusPos={focusPos}
            onHoverNode={(n, x, y) => { setHoverNode(n); if (x != null && y != null) setCursor({ x, y }); }}
            onHoverAgent={setHoverAgent}
            onSelect={setSelectedId}
          />
          <EffectComposer>
            <Bloom intensity={1.4} luminanceThreshold={0.1} luminanceSmoothing={0.9} mipmapBlur />
          </EffectComposer>
        </Canvas>
      )}
      {graphResp && (
        <div style={{ position: 'absolute', top: 8, left: 10, color: palette.mercury[300], fontSize: 10, fontFamily: 'monospace', pointerEvents: 'none' }}>
          graph as of {new Date(graphResp.generatedAt).toLocaleDateString()}
          {graphResp.builtAtCommit && ` · ${graphResp.builtAtCommit.slice(0, 7)}`}
        </div>
      )}
      {!selected && hovered && (
        <div
          style={{
            position: 'absolute',
            left: hoverNode ? cursor.x + 12 : undefined,
            top: hoverNode ? cursor.y + 12 : undefined,
            right: hoverAgent ? 10 : undefined,
            bottom: hoverAgent ? 10 : undefined,
            background: palette.abyss[800],
            border: `1px solid ${palette.mercury[500]}`,
            borderRadius: 6,
            padding: '5px 8px',
            color: palette.mercury[100],
            fontSize: 11,
            fontFamily: 'monospace',
            pointerEvents: 'none',
            maxWidth: 240,
            zIndex: 2,
          }}
        >
          <div style={{ color: hoverAgent ? palette.ember[400] : palette.arc[400] }}>{hovered.label}</div>
          {hovered.source_file && <div style={{ opacity: 0.7 }}>{hovered.source_file}</div>}
        </div>
      )}
      {selected && (
        <div
          style={{
            position: 'absolute',
            top: 8,
            right: 10,
            width: 260,
            maxHeight: 'calc(100% - 16px)',
            overflowY: 'auto',
            background: palette.abyss[800],
            border: `1px solid ${selectedIsAgent ? palette.ember[500] : palette.arc[500]}`,
            borderRadius: 8,
            padding: '10px 12px',
            color: palette.mercury[100],
            fontSize: 11,
            fontFamily: 'monospace',
            zIndex: 2,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div style={{ color: selectedIsAgent ? palette.ember[400] : palette.arc[400], fontSize: 12, fontWeight: 600 }}>
              {selected.label}
            </div>
            <button
              onClick={() => setSelectedId(null)}
              style={{ background: 'none', border: 'none', color: palette.mercury[300], cursor: 'pointer', fontSize: 14, lineHeight: 1 }}
            >
              ×
            </button>
          </div>
          <div style={{ opacity: 0.7, marginTop: 2 }}>{selectedIsAgent ? 'agent' : 'code'} · community {selected.community} · degree {selected.degree}</div>
          {selected.source_file && <div style={{ opacity: 0.7, marginTop: 4, wordBreak: 'break-all' }}>{selected.source_file}</div>}
          {selectedIsAgent && agentProperties && (
            <div style={{ marginTop: 8, opacity: 0.85 }}>
              {Object.entries(agentProperties).map(([k, v]) => (
                Array.isArray(v) || typeof v === 'object' ? null : (
                  <div key={k}><span style={{ opacity: 0.6 }}>{k}:</span> {String(v)}</div>
                )
              ))}
            </div>
          )}
          <div style={{ marginTop: 10, opacity: 0.6 }}>neighbors ({neighborIds.size}{neighborList.length < neighborIds.size ? `, top ${neighborList.length}` : ''})</div>
          <ul style={{ listStyle: 'none', margin: '4px 0 0', padding: 0 }}>
            {neighborList.map((n) => (
              <li key={n.id}>
                <button
                  onClick={() => setSelectedId(n.id)}
                  style={{
                    background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left',
                    color: 'beamTargets' in n ? palette.ember[400] : palette.arc[400],
                    padding: '2px 0', width: '100%', fontFamily: 'monospace', fontSize: 10,
                  }}
                  title={n.source_file}
                >
                  {n.label}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
