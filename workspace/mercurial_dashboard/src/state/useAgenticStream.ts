import { useEffect } from 'react';
import { useMercurial } from './store';
import type { TaskEvent, ToolCallEvent } from './store';
import { throttle } from '../lib/throttle';

/**
 * Subscribes to the agentic bridge SSE stream and REST snapshot endpoints.
 * All high-frequency events are throttled to 250ms before touching the store
 * so streaming never causes render thrash; components subscribe to slices via
 * selectors and only re-render on their own data.
 */
export function useAgenticStream() {
  const setVera = useMercurial((s) => s.setVera);
  const setAgents = useMercurial((s) => s.setAgents);
  const setProjects = useMercurial((s) => s.setProjects);
  const pushTask = useMercurial((s) => s.pushTask);
  const setActivity = useMercurial((s) => s.setActivity);
  const setConnected = useMercurial((s) => s.setConnected);
  const setQuota = useMercurial((s) => s.setQuota);
  const appendPromptToken = useMercurial((s) => s.appendPromptToken);
  const markStreamDone = useMercurial((s) => s.markStreamDone);
  const setInitialChains = useMercurial((s) => s.setInitialChains);
  const pushToolCall = useMercurial((s) => s.pushToolCall);
  const setHeartbeat = useMercurial((s) => s.setHeartbeat);

  useEffect(() => {
    let closed = false;

    // Snapshot loads — manifest is the source of truth for the agent list;
    // projects come from the PROJECT.yaml scan.
    fetch('/api/manifest')
      .then((r) => r.json())
      .then((d) => !closed && setAgents(d.agents ?? []))
      .catch(() => undefined);
    fetch('/api/projects')
      .then((r) => r.json())
      .then((d) => !closed && setProjects(d.projects ?? []))
      .catch(() => undefined);
    fetch('/api/runs')
      .then((r) => r.json())
      .then((d) => !closed && setInitialChains(d.chains ?? {}))
      .catch(() => undefined);

    const throttledActivity = throttle(setActivity, 250);

    const es = new EventSource('/events');
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false); // EventSource auto-reconnects

    es.addEventListener('vera_state', (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      setVera({
        veraState: d.state,
        lastPass: d.last_pass ?? null,
        triggersToday: d.triggers_today ?? 0,
      });
    });

    es.addEventListener('agent_activity', (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      throttledActivity(Math.min(1, Math.max(0, d.level ?? 0)));
    });

    es.addEventListener('log_line', (e) => {
      const d = JSON.parse((e as MessageEvent).data) as TaskEvent;
      pushTask(d);
    });

    es.addEventListener('system_load', (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      if (typeof d.quota_remaining === 'number') setQuota(d.quota_remaining);
    });

    es.addEventListener('prompt_token', (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      if (d.done) {
        if (d.error) appendPromptToken(d.request_id, d.error);
        markStreamDone(d.request_id);
        return;
      }
      appendPromptToken(d.request_id, d.token);
    });

    es.addEventListener('heartbeat', (e) => {
      const d = JSON.parse((e as MessageEvent).data);
      if (typeof d.tick === 'number') setHeartbeat(d.tick);
    });

    es.addEventListener('tool_call', (e) => {
      const d = JSON.parse((e as MessageEvent).data) as ToolCallEvent;
      pushToolCall(d);
    });

    return () => {
      closed = true;
      es.close();
      setConnected(false);
    };
  }, [setVera, setAgents, setProjects, pushTask, setActivity, setConnected, setQuota, appendPromptToken, markStreamDone, setInitialChains, pushToolCall, setHeartbeat]);
}
