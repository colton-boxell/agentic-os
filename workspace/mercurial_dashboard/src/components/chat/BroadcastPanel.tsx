import { memo, useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMercurial } from '../../state/store';
import type { AgentInfo } from '../../state/store';
import { useAgentPrompt } from '../../hooks/useAgentPrompt';
import { springs } from '../../theme/tokens';
import { StatusDot } from '../primitives';
import { MessageBubble } from './MessageBubble';

// ---------------------------------------------------------------------------
// Shared chat message type (mirrors the WP3/WP5 store slice contract)
// ---------------------------------------------------------------------------

export interface ChatMessage {
  id: string;
  role: 'user' | 'agent';
  /** Agent id that owns this message, or '*' for broadcast user messages. */
  agentId: string;
  text: string;
  ts: string; // ISO-8601
  error?: boolean;
}

// ---------------------------------------------------------------------------
// Store slice augmentation shim — real slice lands in WP5; until then these
// selectors cast through `unknown` so this file compiles in isolation.
// ---------------------------------------------------------------------------

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyStore = any;

function useChatMessages(): ChatMessage[] {
  return useMercurial((s: AnyStore) => (s.chatMessages as ChatMessage[] | undefined) ?? []);
}

function useAddChatMessage(): (msg: ChatMessage) => void {
  return useMercurial((s: AnyStore) => s.addChatMessage as (msg: ChatMessage) => void);
}

// ---------------------------------------------------------------------------
// BroadcastPanel props
// ---------------------------------------------------------------------------

interface BroadcastPanelProps {
  lastDispatch: { id: string; prompt: string } | null;
}

// ---------------------------------------------------------------------------
// AgentBroadcastThread — per-agent collapsible thread
// ---------------------------------------------------------------------------

interface AgentBroadcastThreadProps {
  agent: AgentInfo;
  lastDispatch: { id: string; prompt: string } | null;
}

const AgentBroadcastThread = memo(function AgentBroadcastThread({
  agent,
  lastDispatch,
}: AgentBroadcastThreadProps) {
  const [open, setOpen] = useState(true);

  const addChatMessage = useAddChatMessage();
  const chatMessages = useChatMessages();

  const { status, streamText, rateLimitSecs, send } = useAgentPrompt(
    (c: { agentId: string; reply: string; error?: boolean }) => {
      addChatMessage({
        id: crypto.randomUUID(),
        role: 'agent',
        agentId: c.agentId,
        text: c.reply,
        ts: new Date().toISOString(),
        error: c.error,
      });
    },
  );

  // Fan-out: send this agent the broadcast prompt whenever lastDispatch changes
  useEffect(() => {
    if (!lastDispatch) return;
    send(agent.id, lastDispatch.prompt);
  }, [lastDispatch?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Determine StatusDot color and glow
  const hasReply = chatMessages.some((m) => m.agentId === agent.id);

  const statusDotColor: 'arc' | 'volt' | 'ember' | 'mercury' =
    status === 'error' ? 'ember' : status === 'sending' ? 'mercury' : 'arc';

  const statusDotGlow: boolean =
    status === 'error' ? true : status === 'sending' ? true : hasReply;

  // State chip label
  let chipLabel: string;
  if (status === 'sending') {
    chipLabel = 'streaming…';
  } else if (rateLimitSecs !== null && rateLimitSecs > 0) {
    chipLabel = `rate limited ${rateLimitSecs}s`;
  } else if (status === 'error') {
    const errMsg =
      chatMessages
        .filter((m) => m.agentId === agent.id && m.error)
        .slice(-1)[0]?.text ?? 'error';
    chipLabel = errMsg.length > 30 ? errMsg.slice(0, 30) : errMsg;
  } else if (hasReply) {
    chipLabel = 'done';
  } else {
    chipLabel = '';
  }

  // Thread messages: broadcast user messages + this agent's messages, sorted by ts
  const threadMessages = chatMessages
    .filter((m) => m.agentId === agent.id || m.agentId === '*')
    .sort((a, b) => a.ts.localeCompare(b.ts));

  return (
    <div className="glass-deep rounded-xl overflow-hidden">
      {/* Header */}
      <div
        className="flex items-center gap-2 px-4 py-2.5 cursor-pointer"
        onClick={() => setOpen((o) => !o)}
        role="button"
        aria-expanded={open}
      >
        <StatusDot color={statusDotColor} glow={statusDotGlow} />

        <span className="text-sm font-extralight text-mercury-200 flex-1 truncate">
          {agent.name}
        </span>

        {chipLabel && (
          <span className="label-mercurial shrink-0">{chipLabel}</span>
        )}

        {/* Collapse chevron — ▶ rotated 90° when open, springs.fluid */}
        <motion.span
          animate={{ rotate: open ? 90 : 0 }}
          transition={springs.fluid}
          className="shrink-0 text-[8px] text-mercury-600"
          style={{ display: 'inline-block' }}
        >
          ▶
        </motion.span>
      </div>

      {/* Body */}
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={springs.fluid}
            style={{ overflow: 'hidden' }}
          >
            <div className="px-4 pb-3 space-y-2">
              {threadMessages.map((m) => (
                <MessageBubble key={m.id} role={m.role} agentName={m.role === 'agent' ? agent.name : undefined} text={m.text} error={m.error} />
              ))}

              {/* Pending agent bubble while streaming */}
              {status === 'sending' && (
                <MessageBubble
                  role="agent"
                  agentName={agent.name}
                  text={streamText}
                  pending={!streamText}
                />
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
});

// ---------------------------------------------------------------------------
// BroadcastPanel — root
// ---------------------------------------------------------------------------

export const BroadcastPanel = memo(function BroadcastPanel({
  lastDispatch,
}: BroadcastPanelProps) {
  const agents = useMercurial((s) => s.agents);

  if (lastDispatch === null) {
    return (
      <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
        <div className="flex flex-1 items-center justify-center text-center">
          <span className="text-sm font-extralight text-mercury-600">
            broadcast a prompt to all {agents.length} agents
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4">
      {agents.map((agent) => (
        <AgentBroadcastThread
          key={agent.id}
          agent={agent}
          lastDispatch={lastDispatch}
        />
      ))}
    </div>
  );
});
