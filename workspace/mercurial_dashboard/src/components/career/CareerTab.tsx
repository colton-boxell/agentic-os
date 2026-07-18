import { memo, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { springs } from '../../theme/tokens';

type Milestone = {
  id: string; name: string; phase: string; status: string;
  window_start: string | null; target: string | null;
  actions: string[]; notes: string;
};
type Roadmap = {
  generated: string; phase_line: string;
  open_now: Milestone[]; upcoming_30d: Milestone[]; in_progress: Milestone[];
  scheduled: Milestone[]; backlog: Milestone[]; done: Milestone[];
  warnings: string[];
};

// Ordered phases — milestones are grouped in this sequence.
const PHASE_ORDER = ['apprentice', 'red_seal_prep', 'post_red_seal', 'contracting'];
const PHASE_LABELS: Record<string, string> = {
  apprentice: 'Apprentice',
  red_seal_prep: 'Red Seal Prep',
  post_red_seal: 'Post Red Seal',
  contracting: 'Contracting',
};

// Checkbox click cycle: pending/open → in_progress → done → pending
const NEXT_STATUS: Record<string, string> = {
  pending: 'in_progress',
  open: 'in_progress',
  in_progress: 'done',
  done: 'pending',
  skipped: 'pending',
};

function allMilestones(data: Roadmap): Milestone[] {
  return [
    ...data.open_now,
    ...data.in_progress,
    ...data.upcoming_30d,
    ...data.scheduled,
    ...data.backlog,
    ...data.done,
  ];
}

function groupByPhase(milestones: Milestone[]): Map<string, Milestone[]> {
  const map = new Map<string, Milestone[]>();
  for (const phase of [...PHASE_ORDER, 'backlog']) map.set(phase, []);
  for (const m of milestones) {
    const key = PHASE_ORDER.includes(m.phase) ? m.phase : 'backlog';
    map.get(key)!.push(m);
  }
  return map;
}

function doneIds(milestones: Milestone[]): Set<string> {
  return new Set(milestones.filter((m) => m.status === 'done').map((m) => m.id));
}

export const CareerTab = memo(function CareerTab() {
  const [data, setData] = useState<Roadmap | null>(null);
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState<Record<string, boolean>>({}); // id → in-flight
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/career/roadmap')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setFailed(true));
  }, []);

  async function toggle(milestone: Milestone) {
    if (!data) return;
    const nextStatus = NEXT_STATUS[milestone.status] ?? 'in_progress';
    const prev = milestone.status;

    // Optimistic update
    const patchMilestone = (m: Milestone) =>
      m.id === milestone.id ? { ...m, status: nextStatus } : m;
    const optimistic: Roadmap = {
      ...data,
      open_now: data.open_now.map(patchMilestone),
      in_progress: data.in_progress.map(patchMilestone),
      upcoming_30d: data.upcoming_30d.map(patchMilestone),
      scheduled: data.scheduled.map(patchMilestone),
      backlog: data.backlog.map(patchMilestone),
      done: data.done.map(patchMilestone),
    };
    setData(optimistic);
    setPending((p) => ({ ...p, [milestone.id]: true }));
    setError(null);

    try {
      const res = await fetch(`/api/career/roadmap/${milestone.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error ?? `HTTP ${res.status}`);
      }
    } catch (err) {
      // Revert on failure
      const revert = (m: Milestone) =>
        m.id === milestone.id ? { ...m, status: prev } : m;
      setData((d) =>
        d
          ? {
              ...d,
              open_now: d.open_now.map(revert),
              in_progress: d.in_progress.map(revert),
              upcoming_30d: d.upcoming_30d.map(revert),
              scheduled: d.scheduled.map(revert),
              backlog: d.backlog.map(revert),
              done: d.done.map(revert),
            }
          : d
      );
      setError(err instanceof Error ? err.message : 'update failed');
    } finally {
      setPending((p) => { const n = { ...p }; delete n[milestone.id]; return n; });
    }
  }

  if (failed) return (
    <div className="glass flex h-full items-center justify-center text-xs text-mercury-500">
      credential roadmap unavailable
    </div>
  );
  if (!data) return null;

  const milestones = allMilestones(data);
  const grouped = groupByPhase(milestones);
  // doneIds is computed but not currently used for locking (phase-lock is deferred)
  void doneIds(milestones);

  return (
    <section className="glass flex h-full flex-col overflow-hidden" aria-label="Career credentials">
      {/* Header */}
      <div className="border-b border-white/[0.06] px-6 py-4 flex items-baseline justify-between">
        <div>
          <div className="label-mercurial">credentials</div>
          <div className="mt-0.5 text-xs font-extralight text-mercury-500">{data.phase_line}</div>
        </div>
        <AnimatePresence>
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={springs.fluid}
              className="text-xs text-ember-400"
            >
              {error}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {[...PHASE_ORDER, 'backlog'].map((phase) => {
          const items = grouped.get(phase) ?? [];
          if (!items.length) return null;
          return (
            <div key={phase}>
              <div className="label-mercurial mb-2 text-mercury-600 uppercase tracking-mercurial">
                {PHASE_LABELS[phase] ?? phase}
              </div>
              <ul className="space-y-2">
                {items.map((m) => (
                  <MilestoneCard
                    key={m.id}
                    milestone={m}
                    locked={false}
                    inFlight={!!pending[m.id]}
                    expanded={expanded === m.id}
                    onToggle={() => toggle(m)}
                    onExpand={() => setExpanded(expanded === m.id ? null : m.id)}
                  />
                ))}
              </ul>
            </div>
          );
        })}

        {data.warnings.map((w) => (
          <p key={w} className="text-xs text-amber-400">⚠ {w}</p>
        ))}
      </div>
    </section>
  );
});

function MilestoneCard({
  milestone, locked, inFlight, expanded, onToggle, onExpand,
}: {
  milestone: Milestone;
  locked: boolean;
  inFlight: boolean;
  expanded: boolean;
  onToggle: () => void;
  onExpand: () => void;
}) {
  const checkRef = useRef<HTMLInputElement>(null);
  const { status } = milestone;
  const isDone = status === 'done';
  const isProgress = status === 'in_progress';

  useEffect(() => {
    if (checkRef.current) checkRef.current.indeterminate = isProgress;
  }, [isProgress]);

  return (
    <li className={`glass-deep overflow-hidden rounded-xl transition-opacity ${locked ? 'opacity-40 pointer-events-none' : ''}`}>
      <div className="flex items-start gap-3 px-4 py-2.5">
        {/* Checkbox */}
        <div className="relative mt-0.5 flex-shrink-0">
          {inFlight ? (
            <div className="h-4 w-4 rounded border border-white/20 flex items-center justify-center">
              <div className="h-2 w-2 rounded-full border border-arc-400 border-t-transparent animate-spin" />
            </div>
          ) : (
            <input
              ref={checkRef}
              type="checkbox"
              checked={isDone}
              onChange={onToggle}
              disabled={locked}
              aria-label={`Mark ${milestone.name} as ${NEXT_STATUS[status] ?? 'in_progress'}`}
              className="h-4 w-4 cursor-pointer rounded border-white/20 bg-white/5 text-arc-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
            />
          )}
        </div>

        {/* Content */}
        <button
          type="button"
          className="flex-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 rounded"
          onClick={onExpand}
        >
          <span className={`text-sm font-extralight ${isDone ? 'line-through text-mercury-500' : isProgress ? 'text-volt-400' : 'text-mercury-100'}`}>
            {milestone.name}
          </span>
          {milestone.target && (
            <span className="block mt-0.5 text-[10px] font-light tracking-mercurial text-mercury-500">
              target {milestone.target}
            </span>
          )}
        </button>
      </div>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={springs.fluid}
            className="overflow-hidden"
          >
            <div className="space-y-1 border-t border-white/[0.06] px-4 pb-3 pt-2">
              {milestone.actions.map((a) => (
                <div key={a} className="text-[10px] font-light text-mercury-400">→ {a}</div>
              ))}
              {milestone.notes && (
                <div className="label-mercurial italic text-mercury-500 mt-1">{milestone.notes}</div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}

export default CareerTab;
