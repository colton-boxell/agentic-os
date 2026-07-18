import { useEffect, useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { springs, palette } from '../../theme/tokens';
import { DrillCard, DrillQuestion } from './DrillCard';
import { useMercurial } from '../../state/store';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface Bank {
  id: string;
  course: string;
  total_questions: number;
}

interface LatestExam {
  exam: string | null;
  date?: string;
  pdf?: string;
  path?: string;
  question_count?: number;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function todayEdmonton(): string {
  return new Date().toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' });
}

function isDue(q: DrillQuestion & { sr?: { next_review?: string } | null }): boolean {
  if (!q.sr || !q.sr.next_review) return true;
  return q.sr.next_review <= todayEdmonton();
}

function shuffle<T>(arr: T[]): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// ---------------------------------------------------------------------------
// StudySpace
// ---------------------------------------------------------------------------

export function StudySpace() {
  const [bank, setBank]                 = useState<string>('network_plus');
  const studyBank                       = useMercurial((s) => s.studyBank);
  const setStudyBank                    = useMercurial((s) => s.setStudyBank);
  const [banks, setBanks]               = useState<Bank[]>([]);
  const [queue, setQueue]               = useState<DrillQuestion[]>([]);
  const [currentIdx, setCurrentIdx]     = useState<number>(0);
  const [answers, setAnswers]           = useState<Map<string, 'a' | 'b' | 'c' | 'd'>>(new Map());
  const [loading, setLoading]           = useState<boolean>(true);
  const [latestExam, setLatestExam]     = useState<LatestExam | null>(null);
  const [examPanelOpen, setExamPanelOpen] = useState<boolean>(false);

  // ── Fetch banks once on mount ─────────────────────────────────────────────
  useEffect(() => {
    fetch('/api/education/banks')
      .then(r => r.json())
      .then(d => setBanks(d.banks ?? []))
      .catch(() => {});
  }, []);

  // ── Fetch drill + latest exam when bank changes ───────────────────────────
  const loadBank = useCallback((b: string) => {
    setLoading(true);
    setAnswers(new Map());
    setCurrentIdx(0);

    Promise.all([
      fetch(`/api/education/drill?bank=${b}`).then(r => r.json()),
      fetch(`/api/education/latest-exam?bank=${b}`).then(r => r.json()),
    ]).then(([drillData, examData]) => {
      const allQuestions: DrillQuestion[] = drillData.questions ?? [];
      const dueCards = shuffle(allQuestions.filter(isDue));
      setQueue(dueCards);
      setLatestExam(examData);
    }).catch(() => {
      setQueue([]);
    }).finally(() => setLoading(false));
  }, []);

  useEffect(() => { loadBank(bank); }, [bank, loadBank]);

  // A roadmap "drill" link (CareerPanel) requests a specific bank via the store.
  useEffect(() => {
    if (studyBank) {
      setBank(studyBank);
      setStudyBank(null);
    }
  }, [studyBank, setStudyBank]);

  // ── Answer handler ────────────────────────────────────────────────────────
  const handleAnswer = useCallback((choice: 'a' | 'b' | 'c' | 'd') => {
    const q = queue[currentIdx];
    if (!q || answers.has(q.id)) return;
    setAnswers(prev => new Map(prev).set(q.id, choice));

    const isCorrect = choice === q.answer;
    fetch('/api/education/review', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-mercurial-token': (window as any).__MERCURIAL_TOKEN__ ?? '',
      },
      body: JSON.stringify({ bank, question_id: q.id, quality: isCorrect ? 4 : 1 }),
    }).catch(() => {});
  }, [queue, currentIdx, answers, bank]);

  // ── Derived counts ────────────────────────────────────────────────────────
  const dueCount    = queue.length;
  const answeredCount = answers.size;
  const correctCount  = [...answers.entries()].filter(([id, choice]) => {
    const q = queue.find(q => q.id === id);
    return q && q.answer === choice;
  }).length;

  const sessionDone = !loading && queue.length > 0 && currentIdx >= queue.length;
  const queueEmpty  = !loading && queue.length === 0;
  const currentQ    = queue[currentIdx];

  // ── Restart ───────────────────────────────────────────────────────────────
  const handleRestart = useCallback(() => {
    setAnswers(new Map());
    setCurrentIdx(0);
    // Reshuffle all due cards (reload to pick up fresh SR state)
    loadBank(bank);
  }, [bank, loadBank]);

  // ── Next card ─────────────────────────────────────────────────────────────
  const handleNext = useCallback(() => {
    setCurrentIdx(i => i + 1);
  }, []);

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="glass flex min-h-0 flex-1 flex-col">
      {/* Header bar */}
      <div className="flex items-center justify-between border-b border-white/[0.05] px-5 py-4">
        <span className="label-mercurial">study space</span>

        {/* Bank selector */}
        <select
          value={bank}
          onChange={e => setBank(e.target.value)}
          className="rounded-lg border border-white/[0.07] bg-white/[0.03] px-3 py-1 text-[11px] font-light tracking-mercurial text-mercury-300 focus:outline-none focus:ring-2 focus:ring-arc-500/60"
        >
          {banks.map(b => (
            <option key={b.id} value={b.id}>{b.course}</option>
          ))}
          {/* Fallback if banks haven't loaded yet */}
          {banks.length === 0 && (
            <option value={bank}>{bank}</option>
          )}
        </select>

        {/* Due badge */}
        <span className="text-xs font-light text-volt-400">
          {dueCount} due
        </span>
      </div>

      {/* Main area */}
      <div className="flex flex-1 flex-col items-center justify-center p-6 gap-6">
        {loading ? (
          <span className="animate-pulse text-mercury-500 text-sm">loading…</span>
        ) : (sessionDone || queueEmpty) ? (
          /* All caught up state */
          <div className="flex flex-col items-center gap-4 text-center">
            <span className="label-mercurial text-volt-400 text-base">all caught up ✓</span>
            {sessionDone && (
              <p className="text-sm font-extralight text-mercury-400">
                {correctCount} correct / {answeredCount} answered
              </p>
            )}
            {queueEmpty && (
              <p className="text-sm font-extralight text-mercury-500">
                no cards due today — come back tomorrow
              </p>
            )}
            <button
              onClick={handleRestart}
              className="rounded-xl border border-arc-500/40 bg-arc-500/10 px-5 py-2 text-sm font-light tracking-mercurial text-arc-400 hover:bg-arc-500/20 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60"
            >
              restart session
            </button>
          </div>
        ) : currentQ ? (
          <DrillCard
            question={currentQ}
            answered={answers.get(currentQ.id) ?? null}
            onAnswer={handleAnswer}
            onNext={handleNext}
            isLast={currentIdx === queue.length - 1}
          />
        ) : null}
      </div>

      {/* Collapsible latest exam panel */}
      <div className="border-t border-white/[0.05]">
        <button
          onClick={() => setExamPanelOpen(o => !o)}
          className="flex w-full items-center gap-2 px-5 py-3 text-left focus-visible:outline-none"
        >
          <span className="label-mercurial">latest exam</span>
          <motion.span
            animate={{ rotate: examPanelOpen ? 90 : 0 }}
            transition={springs.snap}
            className="text-mercury-500 text-xs"
          >
            ▶
          </motion.span>
        </button>

        <AnimatePresence>
          {examPanelOpen && (
            <motion.div
              key="exam-panel"
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={springs.fluid}
              className="overflow-hidden"
            >
              <div className="glass-deep mx-5 mb-4 rounded-xl p-4 text-sm space-y-1">
                {latestExam?.exam ? (
                  <>
                    <p className="text-mercury-200 font-extralight">
                      {latestExam.exam}
                      {latestExam.date && (
                        <span className="text-mercury-400"> · {latestExam.date}</span>
                      )}
                    </p>
                    {latestExam.pdf && (
                      <p className="font-mono text-xs text-mercury-400 font-extralight">
                        {latestExam.pdf}
                      </p>
                    )}
                    {latestExam.path && (
                      <p className="text-xs text-mercury-600">
                        download via WinSCP from {latestExam.path}
                      </p>
                    )}
                  </>
                ) : (
                  <p className="text-mercury-600">
                    no weekly exam yet — education.drill runs Saturday 08:00
                  </p>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Progress bar */}
      <div className="border-t border-white/[0.05] px-5 py-3">
        <p className="mb-1.5 text-xs font-extralight text-mercury-500">
          {answeredCount} / {dueCount} answered
        </p>
        <div className="h-[3px] w-full overflow-hidden rounded-full bg-white/[0.05]">
          <div
            style={{
              width: dueCount > 0 ? `${(answeredCount / dueCount) * 100}%` : '0%',
              background: `linear-gradient(90deg, ${palette.arc[500]} 0%, ${palette.volt[500]} 50%, ${palette.ember[500]} 100%)`,
              height: '100%',
              borderRadius: 'inherit',
              transition: 'width 0.6s ease',
            }}
          />
        </div>
      </div>
    </div>
  );
}
