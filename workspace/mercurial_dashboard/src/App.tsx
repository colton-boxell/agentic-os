import { memo, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from './state/store';
import { useAgenticStream } from './state/useAgenticStream';
import { NeuralHub } from './components/hub/NeuralHub';
import { TaskRibbons } from './components/stream/TaskRibbons';
import { AutomationCanvas } from './components/canvas/AutomationCanvas';
import { AgentSidebar } from './components/sidebar/AgentSidebar';
import { ProjectsPanel } from './components/projects/ProjectsPanel';
import { CareerTab } from './components/career/CareerTab';
import { CommandVeil } from './components/command/CommandVeil';
import { ReactiveField } from './components/ambient/ReactiveField';
import { StatusDot } from './components/primitives';
import { springs, palette } from './theme/tokens';
import { useWindowSize } from './hooks/useWindowSize';
import { KanbanBoard } from './components/kanban/KanbanBoard';
import { AgentChat } from './components/chat/AgentChat';
import { StudySpace } from './components/study/StudySpace';

// ---------------------------------------------------------------------------
// Connection-lost banner
// ---------------------------------------------------------------------------

const ConnectionBanner = memo(function ConnectionBanner() {
  const connected = useMercurial((s) => s.connected);
  return (
    <AnimatePresence>
      {!connected && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={springs.fluid}
          className="overflow-hidden"
        >
          <div className="border-b border-ember-600/40 bg-ember-600/20 px-4 py-1.5 text-center text-[11px] font-light tracking-mercurial text-ember-300">
            bridge offline · reconnecting…
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
});

// ---------------------------------------------------------------------------
// Quota gauge — 3 px gradient bar fed by quotaRemaining (0..1 or null)
// ---------------------------------------------------------------------------

const QuotaGauge = memo(function QuotaGauge() {
  const quotaRemaining = useMercurial((s) => s.quotaRemaining);
  // null → full bar at 20 % opacity to signal "unknown"
  const pct = quotaRemaining === null ? 1 : Math.max(0, Math.min(1, quotaRemaining));
  const opacity = quotaRemaining === null ? 0.2 : 1;

  return (
    <div
      className="h-[3px] w-40 overflow-hidden rounded-full bg-white/[0.05]"
      title="quota remaining"
    >
      <div
        style={{
          width: `${pct * 100}%`,
          opacity,
          background: `linear-gradient(90deg, ${palette.arc[500]} 0%, ${palette.volt[500]} 50%, ${palette.ember[500]} 100%)`,
          height: '100%',
          borderRadius: 'inherit',
          transition: 'width 0.6s ease, opacity 0.3s ease',
        }}
      />
    </div>
  );
});

// ---------------------------------------------------------------------------
// Vera countdown — next scheduled pass
// Schedule: every 10 min from 06:00–14:00 Edmonton; hourly otherwise.
// ---------------------------------------------------------------------------

function minutesUntilNextPass(): number {
  const now = new Date();
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Edmonton',
    hour: 'numeric',
    minute: 'numeric',
    hour12: false,
  }).formatToParts(now);
  const hour = parseInt(parts.find((p) => p.type === 'hour')!.value, 10);
  const minute = parseInt(parts.find((p) => p.type === 'minute')!.value, 10);
  const remaining = hour >= 6 && hour < 14 ? 10 - (minute % 10) : 60 - minute;
  // On the exact boundary (minute=0 or :10 etc.) return the full interval, not 0
  return remaining === 0 ? (hour >= 6 && hour < 14 ? 10 : 60) : remaining;
}

const VeraCountdown = memo(function VeraCountdown() {
  const [mins, setMins] = useState(minutesUntilNextPass);

  useEffect(() => {
    setMins(minutesUntilNextPass());
    const id = setInterval(() => setMins(minutesUntilNextPass()), 30_000);
    return () => clearInterval(id);
  }, []);

  return (
    <span className="label-mercurial" title="time until next Vera pass">
      vera {mins}m
    </span>
  );
});

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------

export default function App() {
  useAgenticStream();
  const connected = useMercurial((s) => s.connected);
  const centerTab = useMercurial((s) => s.centerTab);
  const setCenterTab = useMercurial((s) => s.setCenterTab);
  const commandVeilOpen = useMercurial((s) => s.commandVeilOpen);
  const { width } = useWindowSize();

  // Below 900 px → single-column read-only view (hub + stream only, no sidebars)
  const isNarrow = width < 900;

  // Ref for "return focus to hub" on Escape
  const hubRef = useRef<HTMLElement>(null);

  // Keyboard navigation: [ = left rail, ] = right rail, Escape = hub
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (commandVeilOpen) return; // let CommandVeil own keys while open
      if (e.key === '[') {
        e.preventDefault();
        (document.querySelector('[data-rail="agents"]') as HTMLElement | null)?.focus();
      } else if (e.key === ']') {
        e.preventDefault();
        (document.querySelector('[data-rail="projects"]') as HTMLElement | null)?.focus();
      } else if (e.key === 'Escape') {
        hubRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [commandVeilOpen]);

  return (
    // overflow-x-auto: below 1280 px the three-rail layout scrolls rather than squishes
    <div className="flex h-full flex-col overflow-x-auto">
      <ReactiveField />
      <CommandVeil />

      {/* min-w-[1280px] enforces layout minimum for three-rail; skipped on narrow
          screens so the single-column view fills the viewport naturally */}
      <div className={`flex flex-1 flex-col p-4 ${isNarrow ? '' : 'min-w-[1280px]'}`}>
        {/* Top bar */}
        <header className="mb-2 flex items-center justify-between px-2">
          <h1 className="text-lg font-thin tracking-wide2 text-mercury-100">
            MERCURIAL
            <span className="ml-3 text-[10px] font-light tracking-mercurial text-mercury-500">
              agentic os
            </span>
          </h1>
          <div className="flex items-center gap-4">
            <VeraCountdown />
            <nav className="flex gap-1">
              {(['hub', 'canvas', 'kanban', 'agents', 'study', 'career'] as const).map((t) => {
                const isDisabled = isNarrow && (t === 'canvas' || t === 'kanban' || t === 'agents' || t === 'study' || t === 'career');
                const label = t === 'hub' ? 'neural hub' : t === 'canvas' ? 'automation' : t === 'kanban' ? 'kanban' : t === 'agents' ? 'agents' : t === 'study' ? 'study' : 'career';
                return (
                  <button
                    key={t}
                    onClick={() => {
                      if (isDisabled) return;
                      setCenterTab(t);
                    }}
                    disabled={isDisabled}
                    className={`rounded-lg px-3 py-1 text-[11px] font-light tracking-mercurial transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 ${
                      centerTab === t
                        ? 'bg-white/[0.06] text-mercury-100'
                        : isDisabled
                          ? 'cursor-not-allowed text-mercury-600'
                          : 'text-mercury-500 hover:text-mercury-300'
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </nav>
            <QuotaGauge />
            <span className="label-mercurial">⌘K</span>
            {/* StatusDot preserved from WP2 */}
            <StatusDot
              color={connected ? 'arc' : 'ember'}
              glow={connected}
              title={connected ? 'bridge connected' : 'bridge offline'}
            />
          </div>
        </header>

        {/* Connection-lost banner — animates in/out below the header row */}
        <ConnectionBanner />

        {/* Three-rail layout */}
        <div className="mt-2 flex min-h-0 flex-1 gap-4">
          {/* Left rail — hidden entirely on narrow screens */}
          {!isNarrow && <AgentSidebar />}

          {/* Center rail */}
          <main
            ref={hubRef}
            tabIndex={-1}
            className="flex min-w-0 flex-1 flex-col gap-4 focus-visible:outline-none"
          >
            {/* Narrow screens always show hub; otherwise respect centerTab */}
            {isNarrow || centerTab === 'hub' ? (
              <>
                <div className="glass shrink-0">
                  <NeuralHub />
                </div>
                <TaskRibbons />
              </>
            ) : centerTab === 'canvas' ? (
              <AutomationCanvas />
            ) : centerTab === 'kanban' ? (
              <div className="flex min-h-0 flex-1 gap-4">
                <div className="flex min-w-0 flex-1 flex-col">
                  <KanbanBoard />
                </div>
                <ProjectsPanel />
              </div>
            ) : centerTab === 'agents' ? (
              <AgentChat />
            ) : centerTab === 'career' ? (
              <CareerTab />
            ) : (
              <StudySpace />
            )}
          </main>

          {/* Right rail — hidden entirely on narrow screens */}
          {/* data-rail="projects" only resolves while kanban tab is mounted; querySelector returns null on other tabs (safe) */}
        </div>
      </div>
    </div>
  );
}
