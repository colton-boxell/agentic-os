import { memo, useState, useMemo, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from '../../state/store';
import type { AgentInfo, TaskEvent } from '../../state/store';
import { springs } from '../../theme/tokens';
import { AgentPromptPane } from './AgentPromptPane';
import { StatusDot } from '../primitives';

/**
 * Agent Sidebar — renders the live agent registry from system/manifest.json
 * (the OS single source of truth; never a hand-kept list). Agents are grouped
 * by project prefix (the part before the first dot in the agent id). Selecting
 * an agent opens the prompt pane for direct, Hermes-routed interaction.
 */

// ---------------------------------------------------------------------------
// Cron countdown helpers
// ---------------------------------------------------------------------------

function matchCronField(val: number, field: string): boolean {
  if (field === '*') return true;
  if (field.startsWith('*/')) return val % parseInt(field.slice(2), 10) === 0;
  if (field.includes('-')) {
    const [a, b] = field.split('-').map(Number);
    return val >= a && val <= b;
  }
  if (field.includes(',')) return field.split(',').map(Number).includes(val);
  return parseInt(field, 10) === val;
}

function nextCronRun(cron: string): Date | null {
  try {
    let expr = cron.trim();
    if (expr === '@daily') expr = '0 0 * * *';
    if (expr === '@hourly') expr = '0 * * * *';
    if (expr === '@weekly') expr = '0 0 * * 0';
    const parts = expr.split(/\s+/);
    if (parts.length !== 5) return null;
    const [mF, hF, domF, monF, dowF] = parts;
    // Advance one minute so we never return "now"
    const start = new Date(Math.ceil(Date.now() / 60000) * 60000 + 60000);
    for (let i = 0; i < 1440; i++) {
      const t = new Date(start.getTime() + i * 60000);
      if (
        matchCronField(t.getMinutes(), mF) &&
        matchCronField(t.getHours(), hF) &&
        matchCronField(t.getDate(), domF) &&
        matchCronField(t.getMonth() + 1, monF) &&
        matchCronField(t.getDay(), dowF)
      ) {
        return t;
      }
    }
    return null;
  } catch {
    return null;
  }
}

function formatCountdown(next: Date): string {
  const diff = next.getTime() - Date.now();
  if (diff <= 0) return 'now';
  const mins = Math.round(diff / 60000);
  if (mins < 60) return `in ${mins}m`;
  const hrs = Math.round(diff / 3600000);
  if (hrs < 24) return `in ${hrs}h`;
  return `in ${Math.round(diff / 86400000)}d`;
}

// ---------------------------------------------------------------------------
// ScheduleChip — updates every 30 s
// ---------------------------------------------------------------------------

const ScheduleChip = memo(function ScheduleChip({ schedule }: { schedule: string }) {
  const [label, setLabel] = useState<string | null>(() => {
    const next = nextCronRun(schedule);
    return next ? formatCountdown(next) : null;
  });

  useEffect(() => {
    const update = () => {
      const next = nextCronRun(schedule);
      setLabel(next ? formatCountdown(next) : null);
    };
    const id = setInterval(update, 30_000);
    return () => clearInterval(id);
  }, [schedule]);

  if (!label) return null;
  return <span className="label-mercurial text-volt-400">{label}</span>;
});

// ---------------------------------------------------------------------------
// AgentRow — single agent entry
// ---------------------------------------------------------------------------

interface AgentRowProps {
  agent: AgentInfo;
  selected: boolean;
  onSelect: () => void;
  lastTask?: TaskEvent;
}

const AgentRow = memo(function AgentRow({ agent, selected, onSelect, lastTask }: AgentRowProps) {
  return (
    <motion.button
      onClick={onSelect}
      whileHover={{ x: 3 }}
      transition={springs.snap}
      className={`flex w-full items-start gap-3 px-5 py-2.5 pl-8 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 ${
        selected ? 'bg-white/[0.05]' : 'hover:bg-white/[0.02]'
      }`}
    >
      <StatusDot
        color={agent.status === 'active' && agent.schedule ? 'arc' : 'mercury'}
        glow={agent.status === 'active' && !!agent.schedule}
        className={`mt-1.5 ${agent.status !== 'active' ? 'opacity-50' : ''}`}
      />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-extralight text-mercury-200">
          {agent.name}
        </span>
        <span className="block truncate text-[10px] font-light tracking-mercurial text-mercury-500">
          {agent.role}
        </span>
        {agent.schedule && <ScheduleChip schedule={agent.schedule} />}
        {lastTask && (
          <span className="block truncate text-[10px] font-light text-mercury-600">
            {lastTask.text}
          </span>
        )}
      </span>
    </motion.button>
  );
});

// ---------------------------------------------------------------------------
// AgentGroup — collapsible group section
// ---------------------------------------------------------------------------

interface AgentGroupProps {
  group: string;
  agents: AgentInfo[];
  selectedAgentId: string | null;
  selectAgent: (id: string | null) => void;
  lastTaskByAgent: Map<string, TaskEvent>;
}

const AgentGroup = memo(function AgentGroup({
  group,
  agents,
  selectedAgentId,
  selectAgent,
  lastTaskByAgent,
}: AgentGroupProps) {
  // Collapse by default for groups with 3+ agents
  const [open, setOpen] = useState(agents.length <= 2);

  return (
    <div>
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 px-5 py-1.5 hover:bg-white/[0.02] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
      >
        <motion.span
          animate={{ rotate: open ? 90 : 0 }}
          transition={springs.fluid}
          className="shrink-0 text-[8px] text-mercury-600"
          style={{ display: 'inline-block' }}
        >
          ▶
        </motion.span>
        <span className="label-mercurial flex-1 text-left">{group}</span>
        <span className="label-mercurial text-mercury-600">{agents.length}</span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={springs.fluid}
            style={{ overflow: 'hidden' }}
          >
            {agents.map((a) => (
              <AgentRow
                key={a.id}
                agent={a}
                selected={a.id === selectedAgentId}
                onSelect={() => selectAgent(a.id === selectedAgentId ? null : a.id)}
                lastTask={lastTaskByAgent.get(a.id)}
              />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
});

// ---------------------------------------------------------------------------
// AgentSidebar — root
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Chevron icons for collapse toggle
// ---------------------------------------------------------------------------

function ChevronLeft() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
      <path
        d="M9 3L5 7l4 4"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function ChevronRight() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
      <path
        d="M5 3l4 4-4 4"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

// ---------------------------------------------------------------------------
// AgentSidebar — root (collapse state is local, NOT in Zustand)
// ---------------------------------------------------------------------------

export const AgentSidebar = memo(function AgentSidebar() {
  const agents = useMercurial((s) => s.agents);
  const tasks = useMercurial((s) => s.tasks);
  const selectedAgentId = useMercurial((s) => s.selectedAgentId);
  const selectAgent = useMercurial((s) => s.selectAgent);
  const [collapsed, setCollapsed] = useState(false);

  // Group agents by project prefix (part before first dot; no-dot → "core")
  const groups = useMemo(() => {
    const map = new Map<string, AgentInfo[]>();
    for (const a of agents) {
      const dot = a.id.indexOf('.');
      const key = dot === -1 ? 'core' : a.id.slice(0, dot);
      const arr = map.get(key) ?? [];
      arr.push(a);
      map.set(key, arr);
    }
    return map;
  }, [agents]);

  // Most recent TaskEvent per agentId (built once per tasks update)
  const lastTaskByAgent = useMemo(() => {
    const map = new Map<string, TaskEvent>();
    for (const t of tasks) {
      const existing = map.get(t.agentId);
      if (!existing || t.ts > existing.ts) map.set(t.agentId, t);
    }
    return map;
  }, [tasks]);

  return (
    <motion.aside
      animate={{ width: collapsed ? 40 : 256 }}
      transition={springs.fluid}
      className="glass relative flex h-full flex-shrink-0 flex-col overflow-hidden"
      data-rail="agents"
      tabIndex={0}
    >
      {/* Toggle — always visible above the animated content layer */}
      <button
        onClick={() => setCollapsed((c) => !c)}
        title={collapsed ? 'expand agents' : 'collapse agents'}
        aria-label={collapsed ? 'expand agents sidebar' : 'collapse agents sidebar'}
        className="absolute right-2 top-3.5 z-10 rounded-md p-1.5 text-mercury-500 transition-colors hover:text-mercury-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
      >
        {collapsed ? <ChevronRight /> : <ChevronLeft />}
      </button>

      {/* Collapsible content — opacity animates; pointer-events off when invisible */}
      <motion.div
        animate={{ opacity: collapsed ? 0 : 1 }}
        transition={springs.fluid}
        style={{ pointerEvents: collapsed ? 'none' : undefined }}
        className="flex flex-1 flex-col overflow-hidden"
      >
        <div className="border-b border-white/[0.06] px-5 py-4 pr-10">
          <div className="label-mercurial">agents</div>
          <div className="mt-0.5 text-xs font-extralight text-mercury-500">
            {agents.length} registered · manifest
          </div>
        </div>

        <div className="flex-1 overflow-y-auto py-2">
          {Array.from(groups.entries()).map(([group, groupAgents]) => (
            <AgentGroup
              key={group}
              group={group}
              agents={groupAgents}
              selectedAgentId={selectedAgentId}
              selectAgent={selectAgent}
              lastTaskByAgent={lastTaskByAgent}
            />
          ))}
        </div>

        <AnimatePresence>
          {selectedAgentId && <AgentPromptPane key={selectedAgentId} />}
        </AnimatePresence>
      </motion.div>
    </motion.aside>
  );
});
