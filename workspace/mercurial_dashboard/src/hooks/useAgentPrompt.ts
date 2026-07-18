import { useState, useRef, useEffect } from 'react';
import { useMercurial } from '../state/store';

export interface PromptCompletion {
  agentId: string;
  prompt: string;
  reply: string;
  error: boolean;
}

export interface UseAgentPromptResult {
  status: 'idle' | 'sending' | 'error';
  streamText: string;
  rateLimitSecs: number | null;
  send: (agentId: string, prompt: string) => Promise<void>;
}

export function useAgentPrompt(onComplete: (c: PromptCompletion) => void): UseAgentPromptResult {
  const [status, setStatus] = useState<'idle' | 'sending' | 'error'>('idle');
  const [currentReqId, setCurrentReqId] = useState<string | null>(null);
  const [rateLimitSecs, setRateLimitSecs] = useState<number | null>(null);

  const inFlightPromptRef = useRef('');
  const inFlightAgentIdRef = useRef('');
  const streamTextRef = useRef('');
  const currentReqIdRef = useRef<string | null>(null);
  currentReqIdRef.current = currentReqId;

  const clearPromptStream = useMercurial((s) => s.clearPromptStream);

  const streamText = useMercurial((s) =>
    currentReqId ? (s.promptStreams.get(currentReqId) ?? '') : ''
  );
  const isDone = useMercurial((s) =>
    currentReqId ? s.doneStreams.has(currentReqId) : false
  );

  // Keep ref in sync with latest stream text each render
  streamTextRef.current = streamText;

  // Rate limit countdown ticker
  useEffect(() => {
    if (rateLimitSecs === null || rateLimitSecs <= 0) return;
    const id = setInterval(() => {
      setRateLimitSecs((s) => {
        if (s === null || s <= 1) return null;
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [rateLimitSecs]);

  // Finalize exchange when SSE stream signals done
  useEffect(() => {
    if (!isDone) return;
    const reqId = currentReqIdRef.current;
    if (!reqId) return;
    const finalText = streamTextRef.current || '(stream ended without content)';
    onComplete({
      agentId: inFlightAgentIdRef.current,
      prompt: inFlightPromptRef.current,
      reply: finalText,
      error: false,
    });
    clearPromptStream(reqId);
    setCurrentReqId(null);
    setStatus('idle');
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isDone, clearPromptStream]);

  // Timeout fallback — if SSE done never arrives (connection drop / proxy issue)
  // surface an error after 120 s so the user isn't stuck staring at a spinner.
  useEffect(() => {
    const reqId = currentReqId;
    if (!reqId) return;
    const timer = setTimeout(() => {
      const partialText = streamTextRef.current;
      onComplete({
        agentId: inFlightAgentIdRef.current,
        prompt: inFlightPromptRef.current,
        reply: partialText || '(no response — SSE stream lost; check connection)',
        error: !partialText,
      });
      clearPromptStream(reqId);
      setCurrentReqId(null);
      setStatus('idle');
    }, 120_000);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentReqId, clearPromptStream]);

  const send = async (agentId: string, prompt: string): Promise<void> => {
    inFlightPromptRef.current = prompt;
    inFlightAgentIdRef.current = agentId;
    const reqId = crypto.randomUUID();
    setCurrentReqId(reqId);
    setStatus('sending');

    try {
      const res = await fetch(`/api/agents/${encodeURIComponent(agentId)}/prompt`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, request_id: reqId }),
      });

      // 429 — Ren quota depleted
      if (res.status === 429) {
        const retryHeader = res.headers.get('Retry-After');
        const secs = retryHeader ? parseInt(retryHeader, 10) : 10;
        setRateLimitSecs(isNaN(secs) ? 10 : secs);
        clearPromptStream(reqId);
        setCurrentReqId(null);
        setStatus('idle');
        return;
      }

      // 501 — WP8 bridge not live yet; fall back to error display
      if (res.status === 501) {
        const errText = 'bridge not live (501) — WP8 pending';
        onComplete({ agentId, prompt, reply: errText, error: true });
        clearPromptStream(reqId);
        setCurrentReqId(null);
        setStatus('error');
        return;
      }

      if (!res.ok) {
        const d = await res.json().catch(() => ({ error: res.statusText }));
        const errText = d.error ?? res.statusText;
        onComplete({ agentId, prompt, reply: errText, error: true });
        clearPromptStream(reqId);
        setCurrentReqId(null);
        setStatus('error');
        return;
      }

      // Success — reply will arrive via SSE prompt_token events;
      // the isDone effect above will finalize when done:true arrives.
    } catch (e) {
      const errText = String(e);
      onComplete({ agentId, prompt, reply: errText, error: true });
      clearPromptStream(reqId);
      setCurrentReqId(null);
      setStatus('error');
    }
  };

  return { status, streamText, rateLimitSecs, send };
}
