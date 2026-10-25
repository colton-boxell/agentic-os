import { memo, useMemo } from 'react';
import * as THREE from 'three';
import { Html } from '@react-three/drei';
import type { LaidOutNode } from './pipelineLayout';
import { bluePaths, CRM_LANE_Y, TRAFFIC_LANE_Y, type BluePathsData, type PathNode } from './bluePaths';
import { makeGlowPointsMaterial } from './pointShader';
import { palette } from '../../theme/tokens';

/**
 * The two blue overlays on top of the layered ember layout: a solid CRM funnel
 * lane below it, and a dashed GA4 traffic path above it that terminates on the
 * chinook_brief output node, with the content gates as labelled ticks along it.
 *
 * Missing data (no ga4_latest.json / no content_gates.json) renders as a dim
 * ghost of the path with "—"/"no data" labels — deliberately different from a
 * present-but-zero funnel, which renders at full opacity with real 0s.
 */

const DIM = 0.25;
const GATE_TICK_HALF = 0.6;

function pathGeometry(nodes: PathNode[]): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  const pts = new Float32Array(nodes.flatMap((n) => n.pos));
  g.setAttribute('position', new THREE.BufferAttribute(pts, 3));
  return g;
}

function pointsGeometry(nodes: PathNode[], missing: boolean): THREE.BufferGeometry {
  const rgb = new THREE.Color(palette.arc[400]);
  const g = new THREE.BufferGeometry();
  const n = nodes.length;
  const pos = new Float32Array(n * 3);
  const col = new Float32Array(n * 3);
  const size = new Float32Array(n);
  const visible = new Float32Array(n);
  const selected = new Float32Array(n);
  nodes.forEach((node, i) => {
    pos.set(node.pos, i * 3);
    // Lightness tracks the count: an empty stage stays a dark blue dot.
    const lit = 0.4 + 0.6 * node.scale;
    col.set([rgb.r * lit, rgb.g * lit, rgb.b * lit], i * 3);
    size[i] = node.scale;
    visible[i] = missing ? DIM : 1;
    selected[i] = 0;
  });
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  g.setAttribute('aVisible', new THREE.BufferAttribute(visible, 1));
  g.setAttribute('aSelected', new THREE.BufferAttribute(selected, 1));
  return g;
}

function Label({ pos, text, dim, row = 0 }: { pos: [number, number, number]; text: string; dim?: boolean; row?: number }) {
  // ponytail: adjacent stage/gate labels sit close together in world space
  // (7 CRM stages, 3 gates, across a fixed 16-unit span) and Html text is
  // fixed-pixel, not distance-scaled — alternating rows is the cheap fix for
  // legibility instead of a real collision-avoidance layout.
  return (
    <Html position={pos} center style={{ pointerEvents: 'none' }}>
      <div
        style={{
          color: palette.arc[400],
          opacity: dim ? 0.45 : 0.95,
          fontSize: 9,
          whiteSpace: 'nowrap',
          fontFamily: 'ui-monospace, monospace',
          transform: `translateY(${-14 - (row % 2) * 16}px)`,
        }}
      >
        {text}
      </div>
    </Html>
  );
}

const BluePaths = memo(function BluePaths({
  crm,
  traffic,
  gates,
  outputs,
}: {
  crm: unknown;
  traffic: unknown;
  gates: unknown;
  outputs: LaidOutNode[];
}) {
  const data: BluePathsData = useMemo(
    () => bluePaths({ crm, traffic, gates }, outputs),
    [crm, traffic, gates, outputs],
  );

  const solid = useMemo(
    () => new THREE.LineBasicMaterial({ color: palette.arc[400], transparent: true, opacity: 0.7 }),
    [],
  );
  const dashed = useMemo(
    () => new THREE.LineDashedMaterial({
      color: palette.arc[400],
      transparent: true,
      opacity: data.traffic.missing ? DIM : 0.7,
      dashSize: 0.45,
      gapSize: 0.35,
    }),
    [data.traffic.missing],
  );
  const pointsMat = useMemo(() => makeGlowPointsMaterial(), []);

  // Polylines are built as THREE.Line objects and mounted via <primitive>:
  // intrinsic <line> resolves to SVGLineElement in this TS setup, not R3F's.
  const crmLine = useMemo(
    () => new THREE.Line(pathGeometry(data.crm.nodes), solid),
    [data.crm.nodes, solid],
  );
  const crmPoints = useMemo(() => pointsGeometry(data.crm.nodes, data.crm.missing), [data.crm]);
  const trafficLine = useMemo(() => {
    const l = new THREE.Line(pathGeometry(data.traffic.nodes), dashed);
    // LineDashedMaterial needs per-vertex distances or the dashes never appear.
    l.computeLineDistances();
    return l;
  }, [data.traffic.nodes, dashed]);
  const trafficPoints = useMemo(
    () => pointsGeometry(data.traffic.nodes, data.traffic.missing),
    [data.traffic],
  );
  const gateTicks = useMemo(() => {
    const pts = data.traffic.gates.flatMap((m) => [
      m.pos[0], m.pos[1] - GATE_TICK_HALF, m.pos[2],
      m.pos[0], m.pos[1] + GATE_TICK_HALF, m.pos[2],
    ]);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pts), 3));
    return g;
  }, [data.traffic.gates]);
  const gateMat = useMemo(
    () => new THREE.LineBasicMaterial({
      color: palette.arc[400],
      transparent: true,
      opacity: data.traffic.gatesMissing ? DIM : 0.75,
    }),
    [data.traffic.gatesMissing],
  );

  return (
    <group>
      {/* CRM funnel — solid lane below the ember flow. */}
      {data.crm.missing ? (
        <Label pos={[0, CRM_LANE_Y, 0]} text="CRM pipeline — no data" dim />
      ) : (
        <>
          <primitive object={crmLine} />
          <points geometry={crmPoints} material={pointsMat} />
          {data.crm.nodes.map((n, i) => (
            <Label key={n.id} pos={n.pos} text={n.label} row={i} />
          ))}
        </>
      )}

      {/* GA4 traffic — dashed lane above, ending on the chinook_brief output. */}
      <primitive object={trafficLine} />
      <points geometry={trafficPoints} material={pointsMat} />
      {data.traffic.nodes.map((n, i) => (
        <Label key={n.id} pos={n.pos} text={n.label} dim={data.traffic.missing} row={i} />
      ))}
      {data.traffic.missing && (
        <Label pos={[0, TRAFFIC_LANE_Y + 1.2, 0]} text="GA4 traffic — no data" dim />
      )}

      {/* Content gates as first-class ticks along the traffic path. */}
      <lineSegments geometry={gateTicks} material={gateMat} />
      {data.traffic.gates.map((m, i) => (
        <Label
          key={m.id}
          pos={[m.pos[0], m.pos[1] - GATE_TICK_HALF - 0.4, m.pos[2]]}
          text={`${m.met ? '●' : '○'} ${m.label}`}
          dim={data.traffic.gatesMissing}
          row={i}
        />
      ))}
    </group>
  );
});

export default BluePaths;
