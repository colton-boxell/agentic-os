import { memo, useState, useRef, useEffect, useMemo } from 'react';
import { useMercurial } from '../../state/store';
import type { ChatMessage } from '../../state/store';
import { useAgentPrompt } from '../../hooks/useAgentPrompt';
import { MessageBubble } from './MessageBubble';
import { BroadcastPanel } from './BroadcastPanel'; // WP4 — exists at integration
import { ActivityPanel } from '../activity/ActivityPanel';

// ---------------------------------------------------------------------------
// AgentChat — persistent chat rail; single-agent or broadcast mode
// ---------------------------------------------------------------------------

export const AgentChat = memo(function AgentChat() {
  const agents = useMercurial((s) => s.agents);
  const chatMode = useMercurial((s) => s.chatMode);
  const chatTargetId = useMercurial((s) => s.chatTargetId);
  const chatMessages = useMercurial((s) => s.chatMessages);
  const setChatMode = useMercurial((s) => s.setChatMode);
  const setChatTarget = useMercurial((s) => s.setChatTarget);
  const addChatMessage = useMercurial((s) => s.addChatMessage);
  const quotaRemaining = useMercurial((s) => s.quotaRemaining);

  const [inputText, setInputText] = useState('');
  const [lastDispatch, setLastDispatch] = useState<{ id: string; prompt: string } | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);

  // Agent grouping — keyed by project prefix (part before first dot)
  const groups = useMemo(() => {
    const map = new Map<string, typeof agents>();
    for (const a of agents) {
      const dot = a.id.indexOf('.');
      const key = dot === -1 ? 'core' : a.id.slice(0, dot);
      (map.get(key) ?? (map.set(key, []), map.get(key)!)).push(a);
    }
    return map;
  }, [agents]);

  // Single-mode prompt hook
  const { status, streamText, rateLimitSecs, send: sendPrompt } = useAgentPrompt((c) => {
    addChatMessage({
      id: crypto.randomUUID(),
      role: 'agent',
      agentId: c.agentId,
      text: c.reply,
      ts: new Date().toISOString(),
      error: c.error,
    });
  });

  // Scroll to bottom on new messages or stream update
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages, streamText]);

  // Filtered thread for single mode
  const thread: ChatMessage[] = chatMode === 'single'
    ? chatMessages.filter(
        (m) => m.agentId === chatTargetId || (m.role === 'user' && m.agentId === chatTargetId),
      )
    : [];

  const targetAgent = agents.find((a) => a.id === chatTargetId);
  const agentName = targetAgent?.name;

  const isRateLimited = rateLimitSecs !== null && rateLimitSecs > 0;

  // Input placeholder
  let placeholder = '';
  if (chatMode === 'broadcast') {
    placeholder = 'broadcast to all agents…';
  } else if (!chatTargetId) {
    placeholder = 'select an agent…';
  } else {
    placeholder = `prompt ${agentName ?? chatTargetId}…`;
  }

  const handleSend = () => {
    const text = inputText.trim();
    if (!text) return;

    if (chatMode === 'single') {
      if (!chatTargetId || status === 'sending' || isRateLimited) return;
      addChatMessage({
        id: crypto.randomUUID(),
        role: 'user',
        agentId: chatTargetId,
        text,
        ts: new Date().toISOString(),
      });
      sendPrompt(chatTargetId, text);
      setInputText('');
    } else {
      // Broadcast mode
      setLastDispatch({ id: crypto.randomUUID(), prompt: text });
      addChatMessage({
        id: crypto.randomUUID(),
        role: 'user',
        agentId: '*',
        text,
        ts: new Date().toISOString(),
      });
      setInputText('');
    }
  };

  const sendDisabled =
    chatMode === 'single'
      ? !chatTargetId || status === 'sending' || !inputText.trim()
      : !inputText.trim();

  return (
    <div className="glass flex min-h-0 flex-1 flex-col">
      {/* Header bar */}
      <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
        {/* Left: label */}
        <div className="label-mercurial">agent chat</div>

        {/* Center: mode pills */}
        <nav className="flex gap-1">
          {(['single', 'broadcast', 'activity'] as const).map((m) => (
            <button
              key={m}
              onClick={() => setChatMode(m)}
              className={`rounded-lg px-3 py-1 text-[11px] font-light tracking-mercurial transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-arc-500/60 ${
                chatMode === m
                  ? 'bg-white/[0.06] text-mercury-100'
                  : 'text-mercury-500 hover:text-mercury-300'
              }`}
            >
              {m}
            </button>
          ))}
        </nav>

        {/* Right: agent picker (single mode only) */}
        {chatMode === 'single' && (
          <div className="flex items-center gap-2">
            <select
              value={chatTargetId ?? ''}
              onChange={(e) => setChatTarget(e.target.value || null)}
              className="rounded-lg border border-white/[0.08] bg-abyss-900/60 px-2 py-1 text-[11px] font-light text-mercury-200 focus:outline-none"
            >
              <option value="">select agent…</option>
              {Array.from(groups.entries()).map(([prefix, groupAgents]) => (
                <optgroup key={prefix} label={prefix}>
                  {groupAgents.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
            {quotaRemaining !== null && (
              <span className="label-mercurial">{quotaRemaining} req left</span>
            )}
          </div>
        )}
      </div>

      {/* Thread area */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {chatMode === 'activity' ? (
          <ActivityPanel />
        ) : chatMode === 'single' ? (
          <>
            {chatTargetId === null ? (
              <p className="text-center text-sm font-extralight text-mercury-600">
                select an agent to begin
              </p>
            ) : (
              <>
                {thread.map((m) => (
                  <MessageBubble
                    key={m.id}
                    role={m.role}
                    agentName={
                      m.role === 'agent'
                        ? agents.find((a) => a.id === m.agentId)?.name
                        : undefined
                    }
                    text={m.text}
                    error={m.error}
                  />
                ))}
                {status === 'sending' && (
                  <MessageBubble
                    role="agent"
                    agentName={agents.find((a) => a.id === chatTargetId)?.name}
                    text={streamText}
                    pending={!streamText}
                  />
                )}
              </>
            )}
          </>
        ) : (
          <BroadcastPanel lastDispatch={lastDispatch} />
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input bar — hidden in activity mode (read-only view) */}
      {chatMode !== 'activity' && (
      <div className="flex gap-2 border-t border-white/[0.06] p-4">
        <textarea
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          rows={2}
          placeholder={placeholder}
          className="w-full resize-none rounded-xl border border-white/[0.08] bg-abyss-900/60 px-3 py-2 text-sm font-extralight text-mercury-100 placeholder:text-mercury-600 focus:border-arc-500/50 focus:outline-none"
        />

        {chatMode === 'single' && isRateLimited ? (
          <div className="self-end whitespace-nowrap rounded-xl border border-volt-400/30 bg-volt-400/10 px-4 py-1.5 text-xs font-light tracking-mercurial text-volt-400">
            try in {rateLimitSecs}s
          </div>
        ) : (
          <button
            onClick={handleSend}
            disabled={sendDisabled}
            className="self-end rounded-xl border border-arc-500/30 bg-arc-600/10 px-4 py-1.5 text-xs font-light tracking-mercurial text-arc-300 transition-colors hover:bg-arc-600/20 disabled:opacity-40"
          >
            send
          </button>
        )}
      </div>
      )}
    </div>
  );
});

export default AgentChat;
