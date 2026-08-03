import { memo, useCallback, useEffect, useRef, useState } from 'react';
import {
  ReactFlow,
  Background,
  useNodesState,
  useEdgesState,
  addEdge,
  type Connection,
  type Node,
  type Edge,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { AnimatePresence, motion } from 'framer-motion';
import { GlassNode } from './GlassNode';
import { SignalChainCanvas } from './SignalChainCanvas';
import { N8nPanel } from './N8nPanel';
import { palette, springs } from '../../theme/tokens';

// abyss-600 (#232330) is defined in tailwind.config but not in tokens.ts;
// kept as a named const here so it tracks the design system semantically.
const ABYSS_600 = '#232330';

/**
 * Automation Canvas — n8n-style drag-and-drop editor for agent routing.
 *
 * Methodology contract (this canvas is a FRONT-END to Vera, never a second
 * orchestrator):
 *  - Node vocabulary = Vera's sense→decide→act rules (sensors: file_stale,
 *    flag_newer_than_state · actions: run_script, telegram · throttle nodes)
 *    plus scheduled-job nodes that map to manifest.json scheduler.jobs.
 *  - GET /api/rules loads the live rules.yaml as a graph.
 *  - Edits are STAGED (POST /api/workflows/stage → data/vera/staged_workflows/)
 *    and only an explicit Apply writes rules.yaml + manifest + cron together,
 *    keeping the nightly drift checker green by construction.
 */
const nodeTypes = { glass: GlassNode };

/** Extended node data — palette-dropped nodes carry subtype + inspector params. */
interface NodeData extends Record<string, unknown> {
  label: string;
  kind: string;
  rule?: string;
  subtype?: string;
  minutes?: number;
  scriptPath?: string;
  messageTemplate?: string;
  workflowName?: string;
  priorityLevel?: number;
}

/** Duck-typed slice of the ReactFlow instance we actually need. */
interface FlowHandle {
  screenToFlowPosition: (pos: { x: number; y: number }) => { x: number; y: number };
}

// ---------------------------------------------------------------------------
// Node palette vocabulary — mirrors Vera's rule vocabulary
// ---------------------------------------------------------------------------
const PALETTE_ITEMS = [
  // Sensors — trigger detection
  { subtype: 'file_stale',            label: 'file stale',            kind: 'sensor',   group: 'Sensors'   },
  { subtype: 'log_failure',           label: 'log failure',           kind: 'sensor',   group: 'Sensors'   },
  { subtype: 'flag_newer_than_state', label: 'flag newer than state', kind: 'sensor',   group: 'Sensors'   },
  // Actions — what runs
  { subtype: 'run_script',            label: 'run script',            kind: 'action',   group: 'Actions'   },
  { subtype: 'telegram_alert',        label: 'telegram alert',        kind: 'action',   group: 'Actions'   },
  { subtype: 'hermes_workflow',       label: 'hermes workflow',       kind: 'action',   group: 'Actions'   },
  // Modifiers
  { subtype: 'throttle',              label: 'throttle',              kind: 'throttle', group: 'Modifiers' },
  { subtype: 'priority',              label: 'priority',              kind: 'modifier', group: 'Modifiers' },
  // Schedule — read-only display; editing is disabled in inspector
  { subtype: 'schedule',              label: 'schedule',              kind: 'schedule', group: 'Schedule'  },
] as const;

const PALETTE_GROUPS = ['Sensors', 'Actions', 'Modifiers', 'Schedule'] as const;

// ---------------------------------------------------------------------------
// YAML preview generator — client-side only; never calls /apply
// ---------------------------------------------------------------------------
function generateYamlPreview(nodes: Node[], edges: Edge[]): string {
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  // Neighbor map so we can locate throttle modifiers adjacent to rule nodes.
  const neighbors = new Map<string, Set<string>>();
  edges.forEach((e) => {
    if (!neighbors.has(e.source)) neighbors.set(e.source, new Set());
    if (!neighbors.has(e.target)) neighbors.set(e.target, new Set());
    neighbors.get(e.source)!.add(e.target);
    neighbors.get(e.target)!.add(e.source);
  });

  const lines: string[] = ['# staged canvas — preview', 'rules:'];

  edges.forEach((edge) => {
    const source = nodeMap.get(edge.source);
    const target = nodeMap.get(edge.target);
    if (!source || !target) return;

    const srcData = source.data as NodeData;
    const tgtData = target.data as NodeData;

    // Locate any throttle modifier connected to either end of this edge.
    let throttleMinutes: number | undefined;
    const adjacentIds = new Set([
      ...(neighbors.get(edge.source) ?? []),
      ...(neighbors.get(edge.target) ?? []),
    ]);
    adjacentIds.forEach((nid) => {
      const n = nodeMap.get(nid);
      if (!n) return;
      const d = n.data as NodeData;
      if (d.kind === 'throttle' && d.minutes != null) {
        throttleMinutes = d.minutes;
      }
    });

    lines.push(`  - id: ${edge.id}`);
    lines.push(`    trigger:`);
    lines.push(`      type: ${srcData.label}`);
    lines.push(`    action:`);
    lines.push(`      type: ${tgtData.label}`);
    if (throttleMinutes != null) {
      lines.push(`    throttle_minutes: ${throttleMinutes}`);
    }
  });

  return lines.join('\n');
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------
export const AutomationCanvas = memo(function AutomationCanvas() {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // UI state
  const [drawerOpen, setDrawerOpen]         = useState(false);
  const [selectedNode, setSelectedNode]     = useState<Node | null>(null);
  const [stageModalOpen, setStageModalOpen] = useState(false);
  const [yamlPreview, setYamlPreview]       = useState('');
  const [hasStagedChanges, setHasStagedChanges] = useState(false);
  const [mode, setMode] = useState<'signal-chain' | 'rules' | 'n8n'>('signal-chain');

  // ReactFlow instance ref — used for screenToFlowPosition in onDrop
  const rfRef = useRef<FlowHandle | null>(null);

  // Load live rules from bridge on mount
  useEffect(() => {
    fetch('/api/rules')
      .then((r) => r.json())
      .then(
        (d: {
          rules: {
            name: string;
            sensor: string;
            action: string;
            throttle_minutes?: number;
          }[];
        }) => {
          const n: Node[] = [];
          const e: Edge[] = [];
          (d.rules ?? []).forEach((rule, i) => {
            const y = 40 + i * 110;
            n.push(
              {
                id: `${rule.name}:sense`,
                type: 'glass',
                position: { x: 40, y },
                data: { label: rule.sensor, kind: 'sensor', rule: rule.name },
              },
              {
                id: `${rule.name}:act`,
                type: 'glass',
                position: { x: 420, y },
                data: {
                  label: rule.action,
                  kind: 'action',
                  rule: rule.name,
                  throttle: rule.throttle_minutes,
                },
              },
            );
            e.push({
              id: `${rule.name}:edge`,
              source: `${rule.name}:sense`,
              target: `${rule.name}:act`,
              animated: true,
              style: { stroke: palette.arc[500], strokeWidth: 1.5 },
            });
          });
          setNodes(n);
          setEdges(e);
        },
      )
      .catch(() => undefined);
  }, [setNodes, setEdges]);

  const onConnect = useCallback(
    (c: Connection) =>
      setEdges((eds) =>
        addEdge(
          { ...c, animated: true, style: { stroke: palette.volt[500], strokeWidth: 1.5 } },
          eds,
        ),
      ),
    [setEdges],
  );

  // ---------------------------------------------------------------------------
  // Palette drag-and-drop
  // ---------------------------------------------------------------------------
  const onDragStart = (
    event: React.DragEvent,
    item: (typeof PALETTE_ITEMS)[number],
  ) => {
    event.dataTransfer.setData(
      'application/reactflow',
      `${item.subtype}|${item.kind}|${item.label}`,
    );
    event.dataTransfer.effectAllowed = 'move';
  };

  const onDrop = useCallback(
    (event: React.DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      const payload = event.dataTransfer.getData('application/reactflow');
      if (!payload || !rfRef.current) return;

      const [subtype, kind, label] = payload.split('|');
      const position = rfRef.current.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      });

      const newNode: Node = {
        id: `${subtype}_${Date.now()}`,
        type: 'glass',
        position,
        data: { label, kind, subtype } as NodeData,
      };

      setNodes((nds) => [...nds, newNode]);
    },
    [setNodes],
  );

  const onDragOver = useCallback((event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  // ---------------------------------------------------------------------------
  // Inspector — node selection + field editing
  // ---------------------------------------------------------------------------
  const onNodeClick = useCallback(
    (_event: React.MouseEvent, node: Node) => {
      setSelectedNode(node);
    },
    [],
  );

  /** Patch data on the active node — updates both nodes state and inspector view. */
  const updateNodeData = useCallback(
    (id: string, patch: Partial<NodeData>) => {
      setNodes((nds) =>
        nds.map((n) => (n.id === id ? { ...n, data: { ...n.data, ...patch } } : n)),
      );
      setSelectedNode((prev) =>
        prev?.id === id ? { ...prev, data: { ...prev.data, ...patch } } : prev,
      );
    },
    [setNodes],
  );

  // ---------------------------------------------------------------------------
  // Stage modal
  // ---------------------------------------------------------------------------
  const openStageModal = () => {
    setYamlPreview(generateYamlPreview(nodes, edges));
    setStageModalOpen(true);
  };

  const doStage = async () => {
    await fetch('/api/workflows/stage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nodes, edges }),
    }).catch(() => undefined);
    setHasStagedChanges(true);
    setStageModalOpen(false);
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------
  return (
    <div className="glass relative flex-1 overflow-hidden">

      {/* ── Header bar ─────────────────────────────────────────────────────── */}
      <div className="absolute left-0 right-0 top-0 z-10 flex items-center justify-between border-b border-white/[0.06] bg-abyss-900/40 px-5 py-3 backdrop-blur-xl">
        <div className="flex items-center gap-2">
          <span className="label-mercurial">automation canvas</span>
          <div className="ml-2 flex items-center gap-1 rounded-lg border border-white/[0.06] p-0.5">
            <button
              onClick={() => setMode('signal-chain')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'signal-chain' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              signal chain
            </button>
            <button
              onClick={() => setMode('rules')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'rules' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              rules
            </button>
            <button
              onClick={() => setMode('n8n')}
              className={`rounded-md px-2 py-0.5 text-[10px] font-light tracking-mercurial ${
                mode === 'n8n' ? 'bg-arc-500/20 text-arc-300' : 'text-mercury-600'
              }`}
            >
              n8n
            </button>
          </div>
          {mode === 'rules' && hasStagedChanges && (
            <span
              className="h-2 w-2 rounded-full bg-volt-500 shadow-glow-volt"
              title="staged changes pending"
            />
          )}
          <span className="ml-1 text-[10px] font-light text-mercury-600">
            {mode === 'signal-chain'
              ? 'live tool-call stream · read-only'
              : mode === 'rules'
                ? 'vera rules.yaml · staged edits only'
                : 'webhooks & third-party integrations · human-authored, read-only here'}
          </span>
        </div>
        {mode === 'rules' && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => setDrawerOpen((o) => !o)}
              className="rounded-lg border border-arc-500/30 bg-arc-500/10 px-3 py-1 text-[10px] font-light tracking-mercurial text-arc-400 hover:bg-arc-500/20"
            >
              +
            </button>
            <button
              onClick={openStageModal}
              className="rounded-lg border border-volt-500/30 bg-volt-500/10 px-3 py-1 text-[10px] font-light tracking-mercurial text-volt-400 hover:bg-volt-500/20"
            >
              stage changes
            </button>
          </div>
        )}
      </div>

      {mode === 'signal-chain' && <SignalChainCanvas />}

      {mode === 'n8n' && (
        <div className="absolute inset-0 top-[52px] p-3">
          <N8nPanel />
        </div>
      )}

      {mode === 'rules' && (
        <>
      {/* ── Canvas drop target ──────────────────────────────────────────────── */}
      <div
        className="absolute inset-0 top-[52px]"
        onDrop={onDrop}
        onDragOver={onDragOver}
      >
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeClick={onNodeClick}
          onPaneClick={() => setSelectedNode(null)}
          onInit={(instance) => { rfRef.current = instance; }}
          onlyRenderVisibleElements
          fitView
          proOptions={{ hideAttribution: true }}
          className="!bg-transparent"
        >
          <Background color={ABYSS_600} gap={24} size={1} />
        </ReactFlow>
      </div>

      {/* ── Palette drawer (slides from left) ──────────────────────────────── */}
      <AnimatePresence>
        {drawerOpen && (
          <motion.div
            initial={{ x: -240 }}
            animate={{ x: 0 }}
            exit={{ x: -240 }}
            transition={springs.fluid}
            className="glass-deep absolute bottom-0 left-0 top-[52px] z-20 flex w-56 flex-col"
          >
            <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-3">
              <span className="label-mercurial">node palette</span>
              <button
                onClick={() => setDrawerOpen(false)}
                className="text-xs text-mercury-500 hover:text-mercury-300"
              >
                ×
              </button>
            </div>
            <div className="flex-1 space-y-4 overflow-y-auto p-3">
              {PALETTE_GROUPS.map((group) => (
                <div key={group}>
                  <div className="label-mercurial mb-2">{group}</div>
                  <div className="space-y-1">
                    {PALETTE_ITEMS.filter((item) => item.group === group).map((item) => (
                      <div
                        key={item.subtype}
                        draggable
                        onDragStart={(e) => onDragStart(e, item)}
                        className="cursor-grab select-none rounded-lg border border-white/[0.06] bg-white/[0.03] px-3 py-2 text-xs font-extralight text-mercury-300 hover:bg-white/[0.06] active:cursor-grabbing"
                      >
                        {item.label}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Inspector panel (slides from right) ────────────────────────────── */}
      <AnimatePresence>
        {selectedNode && (
          <motion.div
            initial={{ x: 240 }}
            animate={{ x: 0 }}
            exit={{ x: 240 }}
            transition={springs.fluid}
            className="glass-deep absolute bottom-0 right-0 top-[52px] z-20 flex w-56 flex-col gap-3 overflow-y-auto p-4"
          >
            {(() => {
              const d = selectedNode.data as NodeData;
              const isReadOnly = d.kind === 'sensor' || d.kind === 'schedule';
              return (
                <>
                  {/* Kind — always read-only */}
                  <div>
                    <div className="label-mercurial mb-1">kind</div>
                    <div className="text-xs font-extralight text-mercury-300">{d.kind}</div>
                  </div>

                  {/* Label — editable for action / throttle / modifier */}
                  <div>
                    <div className="label-mercurial mb-1">label</div>
                    {isReadOnly ? (
                      <div className="text-xs font-extralight text-mercury-300">{d.label}</div>
                    ) : (
                      <input
                        type="text"
                        value={d.label}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, { label: e.target.value })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-arc-500/40"
                      />
                    )}
                  </div>

                  {/* throttle → minutes */}
                  {d.kind === 'throttle' && (
                    <div>
                      <div className="label-mercurial mb-1">minutes</div>
                      <input
                        type="number"
                        min={1}
                        value={d.minutes ?? ''}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, {
                            minutes: e.target.valueAsNumber || undefined,
                          })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-volt-500/40"
                      />
                    </div>
                  )}

                  {/* run_script → script path */}
                  {d.subtype === 'run_script' && (
                    <div>
                      <div className="label-mercurial mb-1">script path</div>
                      <input
                        type="text"
                        value={d.scriptPath ?? ''}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, { scriptPath: e.target.value })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-arc-500/40"
                      />
                    </div>
                  )}

                  {/* telegram_alert → message template */}
                  {d.subtype === 'telegram_alert' && (
                    <div>
                      <div className="label-mercurial mb-1">message template</div>
                      <input
                        type="text"
                        value={d.messageTemplate ?? ''}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, { messageTemplate: e.target.value })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-arc-500/40"
                      />
                    </div>
                  )}

                  {/* hermes_workflow → workflow name */}
                  {d.subtype === 'hermes_workflow' && (
                    <div>
                      <div className="label-mercurial mb-1">workflow name</div>
                      <input
                        type="text"
                        value={d.workflowName ?? ''}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, { workflowName: e.target.value })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-arc-500/40"
                      />
                    </div>
                  )}

                  {/* priority → level 1–10 */}
                  {d.subtype === 'priority' && (
                    <div>
                      <div className="label-mercurial mb-1">priority (1–10)</div>
                      <input
                        type="number"
                        min={1}
                        max={10}
                        value={d.priorityLevel ?? ''}
                        onChange={(e) =>
                          updateNodeData(selectedNode.id, {
                            priorityLevel: e.target.valueAsNumber || undefined,
                          })
                        }
                        className="w-full rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-xs font-extralight text-mercury-100 outline-none focus:border-arc-500/40"
                      />
                    </div>
                  )}

                  {/* Read-only badge for sensor / schedule nodes */}
                  {isReadOnly && (
                    <div className="rounded-lg border border-white/[0.04] bg-white/[0.02] px-3 py-2 text-[10px] font-light text-mercury-600">
                      read-only
                    </div>
                  )}

                  <button
                    onClick={() => setSelectedNode(null)}
                    className="mt-auto rounded-lg border border-white/[0.06] bg-white/[0.03] py-1 text-[10px] font-light text-mercury-500 hover:text-mercury-300"
                  >
                    close
                  </button>
                </>
              );
            })()}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Stage preview modal ─────────────────────────────────────────────── */}
      <AnimatePresence>
        {stageModalOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            className="absolute inset-0 z-30 flex items-center justify-center bg-abyss-950/70 backdrop-blur-sm"
            onClick={(e) => {
              if (e.target === e.currentTarget) setStageModalOpen(false);
            }}
          >
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 12 }}
              transition={springs.fluid}
              className="glass-deep mx-6 flex w-full max-w-lg flex-col gap-4 p-6"
            >
              <div className="flex items-center justify-between">
                <span className="label-mercurial">stage preview</span>
                <span className="text-[10px] font-light text-mercury-600">
                  rules.yaml diff
                </span>
              </div>

              <pre className="max-h-80 overflow-auto rounded-lg border border-white/[0.04] bg-abyss-950/60 p-4 text-[10px] font-light leading-relaxed text-mercury-300">
                {yamlPreview || '# no edges to stage'}
              </pre>

              <div className="flex justify-end gap-3">
                <button
                  onClick={() => setStageModalOpen(false)}
                  className="rounded-lg border border-white/[0.06] bg-white/[0.03] px-4 py-1.5 text-xs font-light text-mercury-500 hover:text-mercury-300"
                >
                  cancel
                </button>
                <button
                  onClick={doStage}
                  className="rounded-lg border border-volt-500/30 bg-volt-500/10 px-4 py-1.5 text-xs font-light text-volt-400 hover:bg-volt-500/20"
                >
                  stage
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
        </>
      )}
    </div>
  );
});
