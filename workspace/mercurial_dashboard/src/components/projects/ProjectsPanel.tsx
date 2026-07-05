import { memo, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs } from '../../theme/tokens';

function timeAgo(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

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

/**
 * Projects tracker — populated by the bridge's PROJECT.yaml scan across the
 * projects root (the same discovery contract sync_workspace.py uses; no
 * parallel registry). Last-activity comes from data-domain mtimes.
 *
 * Cards are expandable (one at a time). Expanded state shows owning agents
 * (clickable → selectAgent), git last-commit (if present), and status badge.
 * Collapse state is local — do NOT lift to Zustand.
 */
export const ProjectsPanel = memo(function ProjectsPanel() {
  const projects = useMercurial((s) => s.projects);
  const selectAgent = useMercurial((s) => s.selectAgent);
  const [expandedName, setExpandedName] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(false);

  const toggle = (name: string) =>
    setExpandedName((prev) => (prev === name ? null : name));

  return (
    <motion.aside
      animate={{ width: collapsed ? 40 : 288 }}
      transition={springs.fluid}
      className="glass relative flex h-full flex-shrink-0 flex-col overflow-hidden"
      data-rail="projects"
      tabIndex={0}
    >
      {/* Toggle — always visible; on the right panel the button sits on the left edge */}
      <button
        onClick={() => setCollapsed((c) => !c)}
        title={collapsed ? 'expand projects' : 'collapse projects'}
        aria-label={collapsed ? 'expand projects panel' : 'collapse projects panel'}
        className="absolute left-2 top-3.5 z-10 rounded-md p-1.5 text-mercury-500 transition-colors hover:text-mercury-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
      >
        {collapsed ? <ChevronLeft /> : <ChevronRight />}
      </button>

      {/* Collapsible content — opacity animates; pointer-events off when invisible */}
      <motion.div
        animate={{ opacity: collapsed ? 0 : 1 }}
        transition={springs.fluid}
        style={{ pointerEvents: collapsed ? 'none' : undefined }}
        className="flex flex-1 flex-col overflow-hidden"
      >
        <div className="border-b border-white/[0.06] px-5 py-4 pl-10">
          <div className="label-mercurial">projects</div>
          <div className="mt-0.5 text-xs font-extralight text-mercury-500">
            {projects.length} tracked · PROJECT.yaml
          </div>
        </div>

        <div className="flex-1 space-y-2 overflow-y-auto p-3">
          {projects.map((p, i) => {
            const isExpanded = expandedName === p.name;
            return (
              <motion.div
                key={p.name}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ ...springs.fluid, delay: i * 0.04 }}
                className="glass-deep overflow-hidden rounded-xl"
              >
                {/* Card header — click to expand */}
                <button
                  onClick={() => toggle(p.name)}
                  className="flex w-full flex-col px-4 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
                >
                  <div className="flex items-center justify-between">
                    <span className="truncate text-sm font-extralight text-mercury-100">
                      {p.name.replace(/_/g, ' ')}
                    </span>
                    <span
                      className={`ml-2 h-1.5 w-1.5 shrink-0 rounded-full ${
                        p.status === 'workspace_only'
                          ? 'bg-mercury-600'
                          : 'bg-volt-500 shadow-glow-volt'
                      }`}
                    />
                  </div>

                  <div className="mt-1 flex items-center justify-between text-[10px] font-light tracking-mercurial text-mercury-500">
                    <span>
                      {p.agentIds.length > 0
                        ? `${p.agentIds.length} agent${p.agentIds.length > 1 ? 's' : ''}`
                        : 'workspace'}
                    </span>
                    <div className="flex items-center gap-2">
                      {p.dataDomain && (
                        <span className="label-mercurial text-mercury-600">
                          {p.dataDomain}
                        </span>
                      )}
                      {p.lastActivity && <span>{timeAgo(p.lastActivity)}</span>}
                    </div>
                  </div>
                </button>

                {/* Expanded detail */}
                <AnimatePresence initial={false}>
                  {isExpanded && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={springs.fluid}
                      className="overflow-hidden"
                    >
                      <div className="space-y-2 border-t border-white/[0.06] px-4 pb-3 pt-2">
                        <span className="label-mercurial text-mercury-500">{p.status}</span>

                        {p.agentIds.length > 0 && (
                          <div className="flex flex-col gap-0.5">
                            {p.agentIds.map((agentId) => (
                              <button
                                key={agentId}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  selectAgent(agentId);
                                }}
                                className="cursor-pointer text-left text-[10px] font-light text-arc-400 hover:text-arc-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
                              >
                                {agentId}
                              </button>
                            ))}
                          </div>
                        )}

                        {/* Git last-commit — populated by WP8 */}
                        {p.lastCommit && (
                          <div className="label-mercurial text-mercury-500" title={p.lastCommit}>
                            {p.lastCommit.length > 60
                              ? p.lastCommit.slice(0, 60) + '…'
                              : p.lastCommit}
                          </div>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            );
          })}

          {projects.length === 0 && (
            <div className="px-2 py-6 text-center text-xs font-extralight text-mercury-600">
              bridge offline — start `npm run bridge`
            </div>
          )}
        </div>
      </motion.div>
    </motion.aside>
  );
});
