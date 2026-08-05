import { create } from 'zustand';
import type { SystemState } from '../theme/tokens';

/** One agent as registered in system/manifest.json — the single source of truth. */
export interface AgentInfo {
  id: string;
  name: string;
  role: string;
  status: string;
  schedule?: string;
  soul?: string;
  boundaries?: string[];
  project?: string;                 // manifest cluster key
  hasAutomation?: boolean;          // derived: manifest agent had an automation block
}

/** One project discovered via PROJECT.yaml scan (same contract as sync_workspace.py). */
export interface ProjectInfo {
  name: string;
  status: string;
  dataDomain?: string;
  agentIds: string[];
  lastActivity?: string; // ISO timestamp from data-domain mtime
  lastCommit?: string;   // WP8: most recent git commit message for the project root
}

/** A task ribbon segment, parsed from Vera's log (ground truth, never synthetic). */
export interface TaskEvent {
  ts: string;
  agentId: string;
  kind: 'trigger' | 'pass' | 'job' | 'alert';
  text: string;
}

/** One tool-call primitive event, from Phase 1's events.jsonl/bus.log/write stream. */
export interface ToolCallEvent {
  ts: string;
  run_id: string;
  agent: string;
  op: string;
  outcome: string;
  detail?: string;
  seq?: number;
}

/** One agent's observed tool-call chain — ops it has actually emitted, in first-seen order. */
export interface AgentChain {
  ops: string[];
  lastEventAt: string | null;
}

interface VeraSlice {
  veraState: SystemState;
  lastPass: string | null;
  triggersToday: number;
  setVera: (s: Partial<Pick<MercurialStore, 'veraState' | 'lastPass' | 'triggersToday'>>) => void;
}

interface AgentsSlice {
  agents: AgentInfo[];
  selectedAgentId: string | null;
  setAgents: (a: AgentInfo[]) => void;
  selectAgent: (id: string | null) => void;
}

interface TasksSlice {
  /** Ring buffer — capped at LOG_RING_MAX so an old session never leaks memory. */
  tasks: TaskEvent[];
  pushTask: (t: TaskEvent) => void;
}

interface ToolCallsSlice {
  chains: Record<string, AgentChain>;
  lastToolCall: ToolCallEvent | null;
  setInitialChains: (chains: Record<string, AgentChain>) => void;
  pushToolCall: (event: ToolCallEvent) => void;
}

interface ProjectsSlice {
  projects: ProjectInfo[];
  setProjects: (p: ProjectInfo[]) => void;
}

interface SystemSlice {
  /** 0..1 — drives ReactiveField intensity and hub breathing amplitude. */
  activityLevel: number;
  connected: boolean;
  quotaRemaining: number | null;
  setActivity: (n: number) => void;
  setConnected: (c: boolean) => void;
  setQuota: (n: number | null) => void;
}

interface UISlice {
  commandVeilOpen: boolean;
  centerTab: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career';
  studyBank: string | null;
  hubMode: '3d' | 'orb';
  setVeil: (open: boolean) => void;
  setCenterTab: (t: 'hub' | 'canvas' | 'kanban' | 'agents' | 'study' | 'career') => void;
  setStudyBank: (b: string | null) => void;
  setHubMode: (m: '3d' | 'orb') => void;
}

/** Streaming token accumulator for prompt exchanges (per request_id). */
export interface PromptStreamSlice {
  promptStreams: Map<string, string>; // request_id → accumulated text
  doneStreams: Set<string>;           // request_ids where done:true has been received
  appendPromptToken: (requestId: string, token: string) => void;
  markStreamDone: (requestId: string) => void;
  clearPromptStream: (requestId: string) => void;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'agent';
  agentId: string; // '*' for broadcast user messages
  text: string;
  ts: string; // ISO
  error?: boolean;
}

export const CHAT_RING_MAX = 200;

interface ChatSlice {
  chatMode: 'single' | 'broadcast';
  chatTargetId: string | null;
  chatMessages: ChatMessage[];
  setChatMode: (m: 'single' | 'broadcast') => void;
  setChatTarget: (id: string | null) => void;
  addChatMessage: (m: ChatMessage) => void;
  clearChat: () => void;
}

export type MercurialStore = VeraSlice &
  AgentsSlice &
  TasksSlice &
  ProjectsSlice &
  SystemSlice &
  UISlice &
  PromptStreamSlice &
  ChatSlice &
  ToolCallsSlice;

export const LOG_RING_MAX = 500;

export const useMercurial = create<MercurialStore>((set) => ({
  // vera
  veraState: 'idle',
  lastPass: null,
  triggersToday: 0,
  setVera: (s) => set(s),

  // agents
  agents: [],
  selectedAgentId: null,
  setAgents: (agents) => set({ agents }),
  selectAgent: (selectedAgentId) => set({ selectedAgentId }),

  // tasks (ring buffer)
  tasks: [],
  pushTask: (t) =>
    set((st) => ({
      tasks:
        st.tasks.length >= LOG_RING_MAX
          ? [...st.tasks.slice(-(LOG_RING_MAX - 1)), t]
          : [...st.tasks, t],
    })),

  // tool calls (Phase 2 tool-call stream; chains feeds PipelineCanvas's Substrate band)
  chains: {},
  // No current consumer — SignalChainCanvas (the only reader) was removed;
  // kept for a future feature that wants the most recent raw tool_call event.
  lastToolCall: null,
  setInitialChains: (chains) => set({ chains }),
  pushToolCall: (event) =>
    set((st) => {
      const existing = st.chains[event.agent];
      if (!existing) return { lastToolCall: event }; // unknown agent — still record for debugging, but don't fabricate a chain entry
      const ops = existing.ops.includes(event.op) ? existing.ops : [...existing.ops, event.op];
      return {
        chains: { ...st.chains, [event.agent]: { ops, lastEventAt: event.ts } },
        lastToolCall: event,
      };
    }),

  // projects
  projects: [],
  setProjects: (projects) => set({ projects }),

  // system
  activityLevel: 0,
  connected: false,
  quotaRemaining: null,
  setActivity: (activityLevel) => set({ activityLevel }),
  setConnected: (connected) => set({ connected }),
  setQuota: (quotaRemaining) => set({ quotaRemaining }),

  // ui
  commandVeilOpen: false,
  centerTab: 'hub',
  studyBank: null,
  hubMode: (localStorage.getItem('hubMode') as '3d' | 'orb') ?? '3d',
  setVeil: (commandVeilOpen) => set({ commandVeilOpen }),
  setCenterTab: (centerTab) => set({ centerTab }),
  setStudyBank: (studyBank) => set({ studyBank }),
  setHubMode: (m) => { localStorage.setItem('hubMode', m); set({ hubMode: m }); },

  // prompt streams (WP6)
  promptStreams: new Map(),
  doneStreams: new Set(),
  appendPromptToken: (requestId, token) =>
    set((st) => {
      const next = new Map(st.promptStreams);
      next.set(requestId, (next.get(requestId) ?? '') + token);
      return { promptStreams: next };
    }),
  markStreamDone: (requestId) =>
    set((st) => {
      const next = new Set(st.doneStreams);
      next.add(requestId);
      return { doneStreams: next };
    }),
  clearPromptStream: (requestId) =>
    set((st) => {
      const streams = new Map(st.promptStreams);
      streams.delete(requestId);
      const done = new Set(st.doneStreams);
      done.delete(requestId);
      return { promptStreams: streams, doneStreams: done };
    }),

  // chat
  chatMode: 'single',
  chatTargetId: null,
  chatMessages: [],
  setChatMode: (chatMode) => set({ chatMode }),
  setChatTarget: (chatTargetId) => set({ chatTargetId }),
  addChatMessage: (m) =>
    set((st) => ({
      chatMessages:
        st.chatMessages.length >= CHAT_RING_MAX
          ? [...st.chatMessages.slice(-(CHAT_RING_MAX - 1)), m]
          : [...st.chatMessages, m],
    })),
  clearChat: () => set({ chatMessages: [] }),
}));
