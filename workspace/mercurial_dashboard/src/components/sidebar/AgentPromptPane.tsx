import { memo, useState } from 'react';
import { motion } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs } from '../../theme/tokens';
import { useAgentPrompt } from '../../hooks/useAgentPrompt';

/**
 * Direct prompt pane for a single agent.
 *
 * Methodology contract (do not bypass):
 *  - POST /api/agents/:id/prompt → the bridge composes SOUL+MEMORY context and
 *    routes through Hermes with a :free model. The dashboard never calls a
 *    model API directly.
 *  - The bridge enforces Ren's rate limits (3s min gap, shared daily counter),
 *    so a busy dashboard cannot starve the cron jobs.
 *  - Responses stream back over the SSE channel as `prompt_token` events.
 */

interface Exchange {
  prompt: string;
  reply: string;
  ts: Date;
}

export const AgentPromptPane = memo(function AgentPromptPane() {
  const agentId = useMercurial((s) => s.selectedAgentId);
  const agent = useMercurial((s) => s.agents.find((a) => a.id === s.selectedAgentId));
  const quotaRemaining = useMercurial((s) => s.quotaRemaining);

  const [prompt, setPrompt] = useState('');
  const [history, setHistory] = useState<Exchange[]>([]);

  const { status, streamText, rateLimitSecs, send: sendPrompt } = useAgentPrompt((c) => {
    setHistory((h) => [...h.slice(-4), { prompt: c.prompt, reply: c.reply, ts: new Date() }]);
  });

  if (!agent || !agentId) return null;

  const isRateLimited = rateLimitSecs !== null && rateLimitSecs > 0;

  const send = async () => {
    if (!prompt.trim() || status === 'sending' || isRateLimited) return;
    const trimmed = prompt.trim();
    setPrompt('');
    await sendPrompt(agentId, trimmed);
  };

  return (
    <motion.div
      initial={{ height: 0, opacity: 0 }}
      animate={{ height: 'auto', opacity: 1 }}
      exit={{ height: 0, opacity: 0 }}
      transition={springs.fluid}
      className="border-t border-white/[0.06]"
    >
      <div className="space-y-3 p-4">
        {/* Header */}
        <div className="flex items-baseline justify-between">
          <div className="text-xs font-light text-mercury-200">{agent.name}</div>
          {quotaRemaining !== null && (
            <div className="label-mercurial">{quotaRemaining} req left</div>
          )}
        </div>

        {agent.boundaries && agent.boundaries.length > 0 && (
          <div className="text-[10px] font-light leading-relaxed text-mercury-500">
            {/* policies/global.md is the live authority; boundaries shown here
                come from the manifest and are enforced server-side */}
            bounds: {agent.boundaries.join(' · ')}
          </div>
        )}

        {/* Session exchange history — last 5, scrollable, clears on agent deselect */}
        {history.length > 0 && (
          <div className="max-h-36 space-y-2 overflow-y-auto">
            {history.map((ex, i) => (
              <div key={i} className="space-y-0.5">
                <div className="truncate text-[10px] font-light text-mercury-400">
                  ↑ {ex.prompt}
                </div>
                <div className="whitespace-pre-wrap break-words text-[10px] font-extralight leading-relaxed text-mercury-200">
                  {ex.reply}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Live streaming reply — shown while sending */}
        {status === 'sending' && (
          <div className="max-h-32 overflow-y-auto whitespace-pre-wrap text-xs font-extralight leading-relaxed text-mercury-300">
            {streamText || (
              <span className="animate-pulse text-mercury-500">routing via hermes…</span>
            )}
          </div>
        )}

        {/* Rate-limit warning */}
        {isRateLimited && (
          <div className="text-[10px] font-light text-volt-400">
            Ren quota depleted — cron jobs have priority
          </div>
        )}

        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) =>
            e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), send())
          }
          rows={3}
          placeholder={`prompt ${agent.name.split(' ')[0].toLowerCase()}…`}
          className="w-full resize-none rounded-xl border border-white/[0.08] bg-abyss-900/60 px-3 py-2 text-sm font-extralight text-mercury-100 placeholder:text-mercury-600 focus:border-arc-500/50 focus:outline-none"
        />

        {/* Send button or rate-limit countdown */}
        {isRateLimited ? (
          <div className="w-full rounded-xl border border-volt-400/30 bg-volt-400/10 py-1.5 text-center text-xs font-light tracking-mercurial text-volt-400">
            rate limited — try in {rateLimitSecs}s
          </div>
        ) : (
          <button
            onClick={send}
            disabled={status === 'sending'}
            className="w-full rounded-xl border border-arc-500/30 bg-arc-600/10 py-1.5 text-xs font-light tracking-mercurial text-arc-300 transition-colors hover:bg-arc-600/20 disabled:opacity-40"
          >
            {status === 'sending' ? 'routing via hermes…' : 'send'}
          </button>
        )}
      </div>
    </motion.div>
  );
});
