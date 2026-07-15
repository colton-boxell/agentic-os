import { memo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { springs, fades } from '../../theme/tokens';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface DrillQuestion {
  id: string;
  section: string;
  question: string;
  options: { a: string; b: string; c: string; d: string };
  answer: 'a' | 'b' | 'c' | 'd';
  explanation: string;
}

export interface DrillCardProps {
  question: DrillQuestion;
  answered: 'a' | 'b' | 'c' | 'd' | null;
  onAnswer: (choice: 'a' | 'b' | 'c' | 'd') => void;
  isLast: boolean;
  onNext: () => void;
}

// ---------------------------------------------------------------------------
// Option styling helpers
// ---------------------------------------------------------------------------

type Choice = 'a' | 'b' | 'c' | 'd';
const CHOICES: Choice[] = ['a', 'b', 'c', 'd'];

function optionClass(
  key: Choice,
  answered: Choice | null,
  correct: Choice,
): string {
  const base =
    'w-full rounded-xl border px-4 py-3 text-left text-sm font-extralight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60';

  if (answered === null) {
    return `${base} border-white/[0.07] bg-white/[0.02] text-mercury-300 hover:bg-white/[0.04]`;
  }

  // After answering
  const isCorrect = key === correct;
  const isChosen  = key === answered;

  if (isCorrect) {
    // correct answer always gets volt styling
    return `${base} border-volt-500/60 bg-volt-500/10 text-volt-300`;
  }
  if (isChosen && !isCorrect) {
    // chosen wrong option gets ember styling
    return `${base} border-ember-500/60 bg-ember-500/10 text-ember-300`;
  }
  // unchosen, not the correct answer — dim
  return `${base} border-white/[0.04] bg-transparent text-mercury-500 opacity-40`;
}

// ---------------------------------------------------------------------------
// DrillCard
// ---------------------------------------------------------------------------

export const DrillCard = memo(function DrillCard({
  question,
  answered,
  onAnswer,
  isLast,
  onNext,
}: DrillCardProps) {
  return (
    <div className="glass rounded-2xl p-6 flex flex-col gap-4 w-full max-w-2xl">
      {/* Section label */}
      <span className="label-mercurial text-mercury-500">{question.section}</span>

      {/* Question text */}
      <p className="text-base font-extralight text-mercury-100 leading-relaxed">
        {question.question}
      </p>

      {/* Options */}
      <div className="flex flex-col gap-2">
        {CHOICES.map((key) => (
          <button
            key={key}
            disabled={answered !== null}
            onClick={() => onAnswer(key)}
            className={optionClass(key, answered, question.answer)}
          >
            <span className="label-mercurial mr-3">{key}</span>
            {question.options[key]}
          </button>
        ))}
      </div>

      {/* Explanation panel — slides in after answering */}
      <AnimatePresence>
        {answered !== null && (
          <motion.div
            key="explanation"
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ ...springs.fluid, duration: fades.base }}
            className="glass-deep rounded-xl p-4 text-sm font-extralight leading-relaxed text-mercury-300"
          >
            <span className="label-mercurial block mb-2">explanation</span>
            {question.explanation}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Footer */}
      <div className="flex justify-end">
        <button
          disabled={answered === null}
          onClick={onNext}
          className={`rounded-xl border px-5 py-2 text-sm font-light tracking-mercurial transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 ${
            answered === null
              ? 'cursor-not-allowed border-white/[0.04] text-mercury-600'
              : 'border-arc-500/40 bg-arc-500/10 text-arc-400 hover:bg-arc-500/20'
          }`}
        >
          {isLast ? 'finish session' : 'next card'}
        </button>
      </div>
    </div>
  );
});
