import { memo, useEffect, useMemo, useState } from 'react';
import { ReactFlow, Background, useNodesState, useEdgesState, type Node, type Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { GlassNode } from './GlassNode';
import { palette } from '../../theme/tokens';
import { useMercurial } from '../../state/store';

const nodeTypes = { glass: GlassNode };

const ROW_HEIGHT = 70;
const COL_WIDTH = 170;

/**
 * Signal-Chain Canvas — the forward data path: data -> [fetch] -> [infer] ->
 * [emit] -> [write] -> product, one row per manifest agent. Topology is
 * observed from real events (Phase 1's tool-call stream), never guessed:
 * an agent with no history yet renders as a single bare label, and a block
 * only appears once that agent has actually emitted that op. Live tool_call
 * events pulse the matching block + its inbound edge.
 */
export const SignalChainCanvas = memo(function SignalChainCanvas() {
  const agents = useMercurial((s) => s.agents);
  const chains = useMercurial((s) => s.chains);
  const lastToolCall = useMercurial((s) => s.lastToolCall);
  const [pulsingNodeId, setPulsingNodeId] = useState<string | null>(null);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // Rebuild the graph whenever the roster or any chain's op list changes.
  // (Cheap: ~60 agents, a handful of ops each — no memo-thrash risk.)
  const rosterKey = useMemo(
    () => agents.map((a) => `${a.id}:${(chains[a.id]?.ops ?? []).join(',')}`).join('|'),
    [agents, chains],
  );

  useEffect(() => {
    const n: Node[] = [];
    const e: Edge[] = [];
    const sortedAgents = [...agents].sort((a, b) => a.id.localeCompare(b.id));

    sortedAgents.forEach((agent, row) => {
      const y = 40 + row * ROW_HEIGHT;
      const ops = chains[agent.id]?.ops ?? [];
      const labelId = `${agent.id}:label`;
      n.push({
        id: labelId,
        type: 'glass',
        position: { x: 20, y },
        data: { label: agent.id, kind: 'schedule' },
      });
      let prevId = labelId;
      ops.forEach((op, col) => {
        const blockId = `${agent.id}:${op}`;
        n.push({
          id: blockId,
          type: 'glass',
          position: { x: 20 + (col + 1) * COL_WIDTH, y },
          data: { label: op, kind: op, pulsing: pulsingNodeId === blockId },
        });
        e.push({
          id: `${blockId}:edge`,
          source: prevId,
          target: blockId,
          animated: true,
          style: { stroke: palette.arc[500], strokeWidth: 1.5 },
        });
        prevId = blockId;
      });
    });

    setNodes(n);
    setEdges(e);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rosterKey, pulsingNodeId, setNodes, setEdges]);

  // Live pulse: a new tool_call landed — flash its block for 600ms.
  useEffect(() => {
    if (!lastToolCall) return;
    const blockId = `${lastToolCall.agent}:${lastToolCall.op}`;
    setPulsingNodeId(blockId);
    const timer = setTimeout(() => setPulsingNodeId(null), 600);
    return () => clearTimeout(timer);
  }, [lastToolCall]);

  return (
    <div className="glass relative flex-1 overflow-hidden">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        fitView
        proOptions={{ hideAttribution: true }}
      >
        <Background />
      </ReactFlow>
    </div>
  );
});
