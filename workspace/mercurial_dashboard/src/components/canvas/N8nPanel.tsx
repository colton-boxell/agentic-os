import { memo, useEffect, useState } from 'react';
import { StatusDot } from '../primitives/StatusDot';

/**
 * n8n panel — read-only view onto the OS's webhook/integration engine.
 *
 * n8n is a SEPARATE automation surface from AutomationCanvas: it never reads
 * or writes Vera's rules.yaml, and this panel never writes to n8n either —
 * workflows are authored by hand in n8n's own editor (opened in a new tab),
 * matching the OS's "human-authored automation runs unattended" model used
 * for calendar_sync. This panel only mirrors state via GET /api/n8n/*.
 */

type N8nStatus = { status: 'online' | 'offline' | 'needs_api_key'; tunnel_url: string | null };
type Workflow = { id: string; name: string; active: boolean; updatedAt: string; webhookPath: string | null };
type Execution = { id: string; workflowId: string; status: string; mode: string; startedAt: string; stoppedAt: string | null };

const POLL_MS = 15000;

export const N8nPanel = memo(function N8nPanel() {
  const [status, setStatus] = useState<N8nStatus | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [showEditorAccess, setShowEditorAccess] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const [s, w, e] = await Promise.all([
          fetch('/api/n8n/status').then((r) => r.json()),
          fetch('/api/n8n/workflows').then((r) => r.json()),
          fetch('/api/n8n/executions').then((r) => r.json()),
        ]);
        if (cancelled) return;
        setStatus(s);
        setWorkflows(w.workflows ?? []);
        setExecutions(e.executions ?? []);
      } catch {
        if (!cancelled) setStatus({ status: 'offline', tunnel_url: null });
      }
    };
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  const dotColor = status?.status === 'online' ? 'arc' : status?.status === 'needs_api_key' ? 'volt' : 'ember';
  const statusLabel =
    status?.status === 'online' ? 'connected'
    : status?.status === 'needs_api_key' ? 'needs API key'
    : status?.status === 'offline' ? 'offline'
    : 'checking…';

  return (
    <section className="glass flex h-full flex-col overflow-hidden" aria-label="n8n integrations">
      <div className="flex items-center justify-between border-b border-white/[0.06] px-6 py-4">
        <div className="flex items-center gap-2">
          <div className="label-mercurial">n8n — webhooks &amp; integrations</div>
          <StatusDot color={dotColor} glow={status?.status === 'online'} title={statusLabel} />
          <span className="text-[10px] text-mercury-500">{statusLabel}</span>
        </div>
        <button
          type="button"
          onClick={() => setShowEditorAccess((v) => !v)}
          className="rounded-lg bg-white/[0.06] px-3 py-1 text-[11px] font-light tracking-mercurial text-mercury-300 hover:text-mercury-100"
        >
          editor access
        </button>
      </div>

      {showEditorAccess && (
        <div className="border-b border-white/[0.06] px-6 py-3 text-xs text-mercury-500">
          n8n's editor has no standing public URL — the public tunnel only forwards{' '}
          <code className="text-mercury-300">/webhook/*</code>, on purpose, so the editor
          and login stay private. To open it, run on the VPS:
          <pre className="mt-2 overflow-x-auto rounded-lg bg-white/[0.03] px-3 py-2 text-[10px] text-mercury-300">
            /usr/local/bin/cloudflared tunnel --url http://127.0.0.1:5678
          </pre>
          then use the printed *.trycloudflare.com URL. Ctrl-C it when you're done.
        </div>
      )}

      {status?.status === 'needs_api_key' && (
        <div className="px-6 py-4 text-xs text-mercury-500">
          n8n is running but the bridge has no API key yet. Use "editor access" above to
          reach it, finish the owner setup, mint a key under Settings → API, then add it as{' '}
          <code className="text-mercury-300">N8N_API_KEY</code> in <code>/opt/data/.env</code>{' '}
          and restart the bridge.
        </div>
      )}
      {status?.status === 'offline' && (
        <div className="px-6 py-4 text-xs text-mercury-500">n8n unreachable — watchdog will restart it within 10 minutes.</div>
      )}

      {status?.status === 'online' && (
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-6 py-4">
          {status.tunnel_url && (
            <div className="text-[10px] text-mercury-500">
              public webhook base: <code className="text-mercury-300">{status.tunnel_url}/webhook/</code>
            </div>
          )}

          <div>
            <div className="mb-2 text-[10px] uppercase tracking-mercurial text-mercury-600">workflows</div>
            {workflows.length === 0 ? (
              <div className="text-xs text-mercury-600">none yet — build one in the editor</div>
            ) : (
              <ul className="flex flex-col gap-1">
                {workflows.map((w) => (
                  <li key={w.id} className="flex items-center justify-between rounded-lg bg-white/[0.03] px-3 py-2 text-xs">
                    <div className="flex items-center gap-2">
                      <StatusDot color={w.active ? 'arc' : 'mercury'} title={w.active ? 'active' : 'inactive'} />
                      <span className="text-mercury-200">{w.name}</span>
                    </div>
                    {w.webhookPath && <code className="text-[10px] text-mercury-500">/webhook/{w.webhookPath}</code>}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <div className="mb-2 text-[10px] uppercase tracking-mercurial text-mercury-600">recent executions</div>
            {executions.length === 0 ? (
              <div className="text-xs text-mercury-600">none yet</div>
            ) : (
              <ul className="flex flex-col gap-1">
                {executions.map((e) => (
                  <li key={e.id} className="flex items-center justify-between rounded-lg bg-white/[0.03] px-3 py-2 text-xs">
                    <span className="text-mercury-300">{e.workflowId}</span>
                    <span className="text-mercury-500">{e.status}</span>
                    <span className="text-[10px] text-mercury-600">{e.startedAt}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </section>
  );
});
