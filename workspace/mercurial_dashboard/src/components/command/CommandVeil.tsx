import { memo, useEffect, useMemo, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs } from '../../theme/tokens';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type ActionKind = 'view' | 'agent' | 'prompt' | 'action';
type DisplayKind = ActionKind | 'recent';

interface ResultItem {
  kind: DisplayKind;
  actionKind: ActionKind;
  id: string;
  label: string;
  sub?: string;
}

interface StoredItem {
  kind: ActionKind;
  id: string;
  label: string;
  sub?: string;
}

// ---------------------------------------------------------------------------
// Recent-commands helpers
// ---------------------------------------------------------------------------

const RECENT_KEY = 'mercurial_recent_commands';
const RECENT_MAX = 10;

function loadRecent(): StoredItem[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? (JSON.parse(raw) as StoredItem[]) : [];
  } catch {
    return [];
  }
}

function saveRecent(item: StoredItem): void {
  const prev = loadRecent();
  const deduped = prev.filter((r) => r.id !== item.id);
  localStorage.setItem(
    RECENT_KEY,
    JSON.stringify([item, ...deduped].slice(0, RECENT_MAX)),
  );
}

// ---------------------------------------------------------------------------
// Static action catalogue
// ---------------------------------------------------------------------------

const STATIC_ACTIONS: ResultItem[] = [
  { kind: 'action', actionKind: 'action', id: 'stage-workflow', label: 'stage workflow' },
  { kind: 'action', actionKind: 'action', id: 'switch-hub',     label: 'switch hub'     },
  { kind: 'action', actionKind: 'action', id: 'switch-canvas',  label: 'switch canvas'  },
];

// ---------------------------------------------------------------------------
// Kind colour map (Tailwind class names only — no hardcoded hex)
// ---------------------------------------------------------------------------

const kindColor: Record<DisplayKind, string> = {
  view:   'text-arc-400',
  agent:  'text-mercury-400',
  prompt: 'text-volt-400',
  action: 'text-ember-400',
  recent: 'text-mercury-600',
};

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

/**
 * Predictive command overlay — ⌘K / Ctrl-K.
 *
 * v2 features:
 * - Recent-commands memory (localStorage, max 10, deduplicated by id)
 * - Prompt mode: "prompt <name>" / "p <name>" → shows agents as 'prompt' results
 * - Static actions: stage workflow, switch hub, switch canvas
 * - Arrow-key navigation with Enter to run highlighted result
 * - Color-coded kind prefix per design-system palette
 */
export const CommandVeil = memo(function CommandVeil() {
  const open         = useMercurial((s) => s.commandVeilOpen);
  const setVeil      = useMercurial((s) => s.setVeil);
  const agents       = useMercurial((s) => s.agents);
  const selectAgent  = useMercurial((s) => s.selectAgent);
  const setCenterTab = useMercurial((s) => s.setCenterTab);

  const [query, setQuery]                 = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [recentItems, setRecentItems]     = useState<StoredItem[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  // Re-load recents and reset state each time the veil opens
  useEffect(() => {
    if (open) {
      setRecentItems(loadRecent());
      setQuery('');
      setSelectedIndex(0);
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [open]);

  // Global ⌘K / Escape
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setVeil(!open);
      }
      if (e.key === 'Escape') setVeil(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, setVeil]);

  // ---------------------------------------------------------------------------
  // Result list — simple .includes() keeps latency well under 200 ms
  // ---------------------------------------------------------------------------
  const results = useMemo<ResultItem[]>(() => {
    const q = query.toLowerCase().trim();

    // Prompt mode: "prompt <name>" or "p <name>"
    if (q.startsWith('prompt ') || /^p\s/.test(q)) {
      const agentQ = q.replace(/^p(rompt)?\s+/, '');
      return agents
        .filter((a) => (a.name + a.id + a.role).toLowerCase().includes(agentQ))
        .slice(0, 8)
        .map(
          (a): ResultItem => ({
            kind: 'prompt',
            actionKind: 'prompt',
            id: a.id,
            label: a.name,
            sub: a.role,
          }),
        );
    }

    // Empty query: recents first, then views + static actions
    if (!q) {
      const recentResults: ResultItem[] = recentItems.map((r) => ({
        kind: 'recent' as const,
        actionKind: r.kind,
        id: r.id,
        label: r.label,
        sub: r.sub,
      }));
      const viewItems: ResultItem[] = [
        { kind: 'view', actionKind: 'view', id: 'hub',    label: 'Neural Hub'        },
        { kind: 'view', actionKind: 'view', id: 'canvas', label: 'Automation Canvas' },
      ];
      return [...recentResults, ...viewItems, ...STATIC_ACTIONS];
    }

    // Standard fuzzy filter
    const views: ResultItem[] = (
      [
        { kind: 'view' as const, actionKind: 'view' as const, id: 'hub',    label: 'Neural Hub'        },
        { kind: 'view' as const, actionKind: 'view' as const, id: 'canvas', label: 'Automation Canvas' },
      ] as ResultItem[]
    ).filter((v) => v.label.toLowerCase().includes(q));

    const ags: ResultItem[] = agents
      .filter((a) => (a.name + a.id + a.role).toLowerCase().includes(q))
      .slice(0, 6)
      .map(
        (a): ResultItem => ({
          kind: 'agent',
          actionKind: 'agent',
          id: a.id,
          label: a.name,
          sub: a.role,
        }),
      );

    const staticFiltered = STATIC_ACTIONS.filter((a) => a.label.includes(q));

    return [...views, ...ags, ...staticFiltered];
  }, [query, agents, recentItems]);

  // Reset keyboard selection when the result list changes
  useEffect(() => setSelectedIndex(0), [results]);

  // ---------------------------------------------------------------------------
  // Run a result
  // ---------------------------------------------------------------------------
  const run = (r: ResultItem) => {
    const ak = r.actionKind;
    if (ak === 'view') {
      setCenterTab(r.id as 'hub' | 'canvas');
    } else if (ak === 'action') {
      if (r.id === 'stage-workflow' || r.id === 'switch-canvas') setCenterTab('canvas');
      else if (r.id === 'switch-hub') setCenterTab('hub');
    } else {
      selectAgent(r.id);
    }
    saveRecent({ kind: ak, id: r.id, label: r.label, sub: r.sub });
    setVeil(false);
  };

  // ---------------------------------------------------------------------------
  // Keyboard navigation
  // ---------------------------------------------------------------------------
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex((i) => Math.min(i + 1, results.length - 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === 'Enter') {
      const target = results[selectedIndex];
      if (target) run(target);
    }
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-start justify-center bg-abyss-950/60 pt-[18vh]"
          onClick={() => setVeil(false)}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97 }}
            transition={springs.snap}
            className="glass-deep w-[480px] overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="agent, view, action… (↑↓ navigate, ↵ run)"
              className="w-full border-b border-white/[0.06] bg-transparent px-5 py-4 text-sm font-extralight tracking-mercurial text-mercury-100 placeholder:text-mercury-600 focus:outline-none"
            />
            <div className="max-h-72 overflow-y-auto py-2">
              {results.map((r, idx) => (
                <button
                  key={`${r.kind}:${r.id}`}
                  onClick={() => run(r)}
                  className={`flex w-full items-baseline gap-3 px-5 py-2 text-left transition-colors ${
                    idx === selectedIndex
                      ? 'bg-white/[0.05]'
                      : 'hover:bg-white/[0.04]'
                  }`}
                >
                  <span className={`label-mercurial w-10 ${kindColor[r.kind]}`}>
                    {r.kind}
                  </span>
                  <span className="text-sm font-extralight text-mercury-200">
                    {r.label}
                  </span>
                  {r.sub && (
                    <span className="truncate text-[10px] font-light text-mercury-500">
                      {r.sub}
                    </span>
                  )}
                </button>
              ))}
              {results.length === 0 && (
                <div className="px-5 py-3 text-[10px] font-light text-mercury-600">
                  no results
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
});
