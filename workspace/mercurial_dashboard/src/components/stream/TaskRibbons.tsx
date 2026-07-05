import { memo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs } from '../../theme/tokens';
import type { TaskEvent } from '../../state/store';

const kindStyle: Record<TaskEvent['kind'], { bar: string; text: string }> = {
  trigger: { bar: 'bg-volt-500', text: 'text-volt-400' },
  pass: { bar: 'bg-arc-500', text: 'text-arc-400' },
  job: { bar: 'bg-mercury-500', text: 'text-mercury-400' },
  alert: { bar: 'bg-ember-500', text: 'text-ember-400' },
};

/**
 * Fluid Task Stream — data ribbons instead of a static list. Each event is a
 * ribbon segment that flows in from the right; color encodes kind. Source is
 * Vera's log (ground truth) parsed by the bridge — never a synthetic task list.
 * The store's ring buffer caps history at 500; we render the last 24.
 */
export const TaskRibbons = memo(function TaskRibbons() {
  const tasks = useMercurial((s) => s.tasks);
  const visible = tasks.slice(-24).reverse();

  return (
    <div className="glass flex-1 overflow-hidden">
      <div className="border-b border-white/[0.06] px-5 py-3">
        <span className="label-mercurial">task stream</span>
        <span className="ml-3 text-[10px] font-light text-mercury-600">
          vera.log · live
        </span>
      </div>

      <div className="h-full space-y-1.5 overflow-y-auto p-4 pb-16">
        <AnimatePresence initial={false}>
          {visible.map((t, i) => {
            const s = kindStyle[t.kind];
            return (
              <motion.div
                key={`${t.ts}-${i}`}
                layout
                initial={{ opacity: 0, x: 40 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
                transition={springs.fluid}
                className="flex items-center gap-3"
              >
                <div className={`h-6 w-0.5 rounded-full ${s.bar}`} />
                <div className="min-w-0 flex-1">
                  <span className={`mr-2 text-[10px] font-light tracking-mercurial ${s.text}`}>
                    {t.agentId}
                  </span>
                  <span className="truncate text-xs font-extralight text-mercury-300">
                    {t.text}
                  </span>
                </div>
                <span className="shrink-0 text-[10px] font-light text-mercury-600">
                  {t.ts.slice(11, 16)}
                </span>
              </motion.div>
            );
          })}
        </AnimatePresence>
        {visible.length === 0 && (
          <div className="py-8 text-center text-xs font-extralight text-mercury-600">
            awaiting stream…
          </div>
        )}
      </div>
    </div>
  );
});
