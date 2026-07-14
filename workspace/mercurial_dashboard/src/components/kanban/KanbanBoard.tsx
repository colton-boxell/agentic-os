import { memo, useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { springs } from '../../theme/tokens';

// ── Types (mirrors bridge shape) ──────────────────────────────────────────────

interface SubItems {
  total: number;
  done:  number;
}

interface KanbanCard {
  key:        string;
  text:       string;
  checked:    boolean;
  doneMarker: boolean;
  column:     'backlog' | 'in_progress' | 'done';
  tag?:       string;
  subItems?:  SubItems;
}

interface Board {
  id:    string;
  label: string;
  cards: KanbanCard[];
}

type Column = 'backlog' | 'in_progress' | 'done';

const COLUMN_LABELS: Record<Column, string> = {
  backlog:     'Backlog',
  in_progress: 'In Progress',
  done:        'Done',
};

const POLL_MS = 60_000;

// ── Fetch helpers ─────────────────────────────────────────────────────────────

async function fetchBoards(): Promise<Board[]> {
  const res = await fetch('/api/todos');
  if (!res.ok) throw new Error(`/api/todos ${res.status}`);
  const { boards } = await res.json();
  return boards as Board[];
}

async function postState(key: string, column: 'backlog' | 'in_progress'): Promise<void> {
  const res = await fetch('/api/todos/state', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ key, column }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error ?? `HTTP ${res.status}`);
  }
}

// ── Card component ────────────────────────────────────────────────────────────

const Card = memo(function Card({
  card,
  onDragStart,
}: {
  card:        KanbanCard;
  onDragStart: (key: string) => void;
}) {
  const isDone     = card.column === 'done';
  const draggable  = !isDone;

  return (
    <div
      draggable={draggable}
      onDragStart={draggable ? () => onDragStart(card.key) : undefined}
      className={`glass-deep rounded-xl px-3 py-2 text-left ${
        draggable ? 'cursor-grab active:cursor-grabbing' : 'cursor-default opacity-60'
      }`}
    >
      <p className="text-sm font-extralight leading-snug text-mercury-100">{card.text}</p>
      <div className="mt-1 flex flex-wrap items-center gap-1.5">
        {card.tag && (
          <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] font-light tracking-mercurial text-mercury-500">
            {card.tag}
          </span>
        )}
        {card.subItems && (
          <span className="text-[10px] font-light tracking-mercurial text-mercury-500">
            {card.subItems.done}/{card.subItems.total}
          </span>
        )}
      </div>
    </div>
  );
});

// ── Column component ──────────────────────────────────────────────────────────

const Column = memo(function Column({
  col,
  cards,
  onDragStart,
  onDrop,
}: {
  col:         Column;
  cards:       KanbanCard[];
  onDragStart: (key: string) => void;
  onDrop:      (col: Column) => void;
}) {
  const [dragOver, setDragOver] = useState(false);
  const isDone = col === 'done';

  return (
    <div
      className="flex min-h-0 flex-1 flex-col"
      onDragOver={(e) => {
        if (isDone) return;
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragOver(false);
        if (!isDone) onDrop(col);
      }}
    >
      {/* Column header */}
      <div className="mb-2 flex items-center justify-between px-1">
        <span className="label-mercurial text-mercury-500 uppercase">{COLUMN_LABELS[col]}</span>
        <span className="label-mercurial text-mercury-600">{cards.length}</span>
      </div>

      {/* Drop zone */}
      <div
        className={`flex flex-1 flex-col gap-2 rounded-xl p-2 transition-colors ${
          dragOver && !isDone
            ? 'bg-arc-500/10 ring-1 ring-arc-500/30'
            : 'bg-white/[0.02]'
        }`}
      >
        {cards.map((card) => (
          <Card key={card.key} card={card} onDragStart={onDragStart} />
        ))}
      </div>
    </div>
  );
});

// ── ErrorToast ────────────────────────────────────────────────────────────────

const ErrorToast = memo(function ErrorToast({ message }: { message: string | null }) {
  return (
    <AnimatePresence>
      {message && (
        <motion.div
          initial={{ opacity: 0, y: -8, x: '-50%' }}
          animate={{ opacity: 1, y: 0, x: '-50%' }}
          exit={{ opacity: 0, y: -8, x: '-50%' }}
          transition={springs.snap}
          // x:'-50%' lives in the motion props, not a Tailwind class — framer-motion
          // owns the inline transform and would clobber -translate-x-1/2
          className="absolute left-1/2 top-4 z-50 rounded-lg border border-ember-600/40 bg-ember-600/20 px-4 py-2 text-[11px] font-light tracking-mercurial text-ember-300 shadow-lg"
        >
          {message}
        </motion.div>
      )}
    </AnimatePresence>
  );
});

// ── KanbanBoard ───────────────────────────────────────────────────────────────

export const KanbanBoard = memo(function KanbanBoard() {
  const [boards, setBoards]         = useState<Board[]>([]);
  const [boardId, setBoardId]       = useState<string>('global');
  const [error, setError]           = useState<string | null>(null);
  const [loading, setLoading]       = useState(true);
  const dragKeyRef                  = useRef<string | null>(null);
  const errorTimerRef               = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Show error toast for 3 s then auto-clear
  const showError = useCallback((msg: string) => {
    setError(msg);
    if (errorTimerRef.current) clearTimeout(errorTimerRef.current);
    errorTimerRef.current = setTimeout(() => setError(null), 3000);
  }, []);

  const load = useCallback(async () => {
    try {
      const next = await fetchBoards();
      setBoards(next);
      // If the active boardId is no longer present, fall back to 'global'
      if (next.length && !next.find(b => b.id === boardId)) {
        setBoardId(next[0].id);
      }
    } catch (err) {
      showError(`Failed to load boards: ${String(err)}`);
    } finally {
      setLoading(false);
    }
  }, [boardId, showError]);

  // Initial load + 60 s polling
  useEffect(() => {
    load();
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [load]);

  const board = boards.find(b => b.id === boardId) ?? null;

  const cardsByColumn = (col: Column): KanbanCard[] =>
    board?.cards.filter(c => c.column === col) ?? [];

  const handleDragStart = useCallback((key: string) => {
    dragKeyRef.current = key;
  }, []);

  const handleDrop = useCallback(async (targetCol: Column) => {
    const key = dragKeyRef.current;
    dragKeyRef.current = null;
    if (!key || !board) return;

    const card = board.cards.find(c => c.key === key);
    if (!card) return;
    if (card.column === targetCol) return;
    if (targetCol === 'done') return; // should never reach here (column blocks drops)
    if (card.column === 'done') return; // done cards not draggable

    const prevColumn = card.column;

    // Optimistic update
    setBoards(prev => prev.map(b =>
      b.id !== boardId ? b : {
        ...b,
        cards: b.cards.map(c =>
          c.key === key ? { ...c, column: targetCol } : c,
        ),
      },
    ));

    try {
      await postState(key, targetCol);
    } catch (err) {
      // Revert on failure
      setBoards(prev => prev.map(b =>
        b.id !== boardId ? b : {
          ...b,
          cards: b.cards.map(c =>
            c.key === key ? { ...c, column: prevColumn } : c,
          ),
        },
      ));
      showError(`Move failed: ${String(err)}`);
    }
  }, [board, boardId, showError]);

  // Sort board selector: 'global' first, rest alphabetical
  const sortedBoards = [...boards].sort((a, b) =>
    a.id === 'global' ? -1 : b.id === 'global' ? 1 : a.label.localeCompare(b.label),
  );

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <span className="label-mercurial text-mercury-600">loading boards…</span>
      </div>
    );
  }

  return (
    <div className="relative flex h-full flex-col gap-3">
      <ErrorToast message={error} />

      {/* Board picker */}
      <div className="flex items-center gap-2 px-1">
        <span className="label-mercurial text-mercury-600">board</span>
        <select
          value={boardId}
          onChange={(e) => setBoardId(e.target.value)}
          className="rounded-lg bg-white/[0.04] px-2 py-1 text-[11px] font-light tracking-mercurial text-mercury-300 focus:outline-none focus:ring-2 focus:ring-arc-500/60"
        >
          {sortedBoards.map(b => (
            <option key={b.id} value={b.id} className="bg-abyss-900">
              {b.id === 'global' ? 'Portfolio' : b.label}
            </option>
          ))}
        </select>
      </div>

      {/* Three columns */}
      <div className="flex min-h-0 flex-1 gap-3 overflow-y-auto">
        {(['backlog', 'in_progress', 'done'] as Column[]).map(col => (
          <Column
            key={col}
            col={col}
            cards={cardsByColumn(col)}
            onDragStart={handleDragStart}
            onDrop={handleDrop}
          />
        ))}
      </div>
    </div>
  );
});
