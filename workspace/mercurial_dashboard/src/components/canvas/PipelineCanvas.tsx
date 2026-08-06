import { memo, useEffect, useState } from 'react';
import { useMercurial } from '../../state/store';
import { StatusDot } from '../primitives/StatusDot';

const POLL_MS = 30000;

type StreamWindow = { revenue: number; expected: number; cost: number; net: number };
type StreamEntry = Record<'30d' | 'ytd' | 'lifetime', StreamWindow>;
type StreamsResponse = {
  generated: string | null;
  streams: Record<string, StreamEntry>;
  total: StreamEntry | null;
};

type Ga4Snapshot = {
  fetched_at: string;
  period_days: number;
  sessions: string;
  pageviews: string;
  users: string;
  referrers: { source: string; sessions: string }[];
  countries: { country: string; sessions: string }[];
};
type SaleRecord = {
  received_at: string; product_name: string; price: string; currency: string;
};
type ProductAnalytics = { ga4: Ga4Snapshot | null; sales: SaleRecord[] };

const mercurialToken = () => (window as any).__MERCURIAL_TOKEN__ ?? '';

const fmt = (n: number) => `$${n.toFixed(2)}`;

export const PipelineCanvas = memo(function PipelineCanvas() {
  const agents = useMercurial((s) => s.agents);
  const chains = useMercurial((s) => s.chains);
  const veraState = useMercurial((s) => s.veraState);
  const lastPass = useMercurial((s) => s.lastPass);
  const triggersToday = useMercurial((s) => s.triggersToday);

  const [streams, setStreams] = useState<StreamsResponse | null>(null);
  const [streamsError, setStreamsError] = useState(false);
  const [pendingCount, setPendingCount] = useState<number | null>(null);
  const [todoUpdatedAt, setTodoUpdatedAt] = useState<string | null>(null);
  const [substrateOpen, setSubstrateOpen] = useState(false);
  const [productDetail, setProductDetail] = useState<ProductAnalytics | null>(null);
  const [productOpen, setProductOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const [s, p, h] = await Promise.all([
          fetch('/api/finance/streams').then((r) => r.json()),
          fetch('/api/todos/proposals', { headers: { 'x-mercurial-token': mercurialToken() } })
            .then((r) => (r.ok ? r.json() : null)).catch(() => null),
          fetch('/api/health').then((r) => r.json()),
        ]);
        if (cancelled) return;
        setStreams(s);
        setStreamsError(false);
        setPendingCount(p && Array.isArray(p.proposals) ? p.proposals.length : null);
        setTodoUpdatedAt(h.todo_updated_at ?? null);
      } catch {
        if (!cancelled) setStreamsError(true);
      }
    };
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  const openProductDetail = async () => {
    setProductOpen((o) => !o);
    if (productDetail) return;
    try {
      const data = await fetch('/api/finance/product-analytics').then((r) => r.json());
      setProductDetail(data);
    } catch {
      setProductDetail({ ga4: null, sales: [] });
    }
  };

  const ACTIVE_WINDOW_MS = 5 * 60_000;
  const now = Date.now();
  const activeCount = Object.values(chains).filter(
    (c) => c.lastEventAt && now - new Date(c.lastEventAt).getTime() < ACTIVE_WINDOW_MS,
  ).length;

  const veraColor = veraState === 'acting' ? 'volt' : veraState === 'sensing' ? 'arc' : 'mercury';

  return (
    <div className="absolute inset-0 top-[52px] overflow-y-auto p-4">
      <div className="flex flex-col gap-3">

        {/* L5 — Allocator */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-1">allocator</div>
          <div className="flex items-center gap-3 text-mercury-400">
            <StatusDot color={veraColor} glow title={veraState} />
            <span>vera: {veraState} · {triggersToday} trigger(s) today</span>
            <span className="text-mercury-600">
              · docs/TODO.md {todoUpdatedAt ? `updated ${new Date(todoUpdatedAt).toLocaleDateString()}` : 'not found'}
            </span>
          </div>
        </section>

        {/* L4 — Streams */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-2">streams (net)</div>
          {streamsError && <div className="text-ember-400">unavailable</div>}
          {!streamsError && !streams && <div className="text-mercury-600">loading…</div>}
          {!streamsError && streams && (
            <div className="flex flex-wrap gap-2">
              {Object.entries(streams.streams).map(([name, entry]) => (
                <div
                  key={name}
                  onClick={name === 'products' ? openProductDetail : undefined}
                  className={`rounded-lg bg-white/[0.03] px-3 py-2 ${name === 'products' ? 'cursor-pointer hover:bg-white/[0.06]' : ''}`}
                >
                  <div className="text-mercury-300">{name}</div>
                  <div className="text-[10px] text-mercury-500">
                    30d {fmt(entry['30d'].net)} · ytd {fmt(entry.ytd.net)} · life {fmt(entry.lifetime.net)}
                  </div>
                </div>
              ))}
            </div>
          )}
          {productOpen && (
            <div className="mt-2 rounded-lg bg-white/[0.03] px-3 py-2 text-[10px] text-mercury-400">
              {!productDetail && 'loading…'}
              {productDetail && !productDetail.ga4 && productDetail.sales.length === 0 && 'no GA4 snapshot or sales yet'}
              {productDetail?.ga4 && (
                <div>
                  ga4: {productDetail.ga4.sessions} sessions · {productDetail.ga4.pageviews} pageviews
                  ({productDetail.ga4.period_days}d, fetched {productDetail.ga4.fetched_at})
                </div>
              )}
              {productDetail && productDetail.sales.length > 0 && (
                <div>{productDetail.sales.length} sale(s) recorded</div>
              )}
            </div>
          )}
        </section>

        {/* L3 — Pipeline stages */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <div className="label-mercurial mb-2">pipeline</div>
          <div className="flex items-center gap-2 overflow-x-auto text-mercury-400">
            {['sense', 'qualify', 'produce'].map((stage) => (
              <div key={stage} className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">{stage}</div>
            ))}
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">
              approve {pendingCount !== null && <span className="text-volt-400">({pendingCount})</span>}
            </div>
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">deliver</div>
            <div className="rounded-lg bg-white/[0.03] px-3 py-2 whitespace-nowrap">
              bill→ledger {streams && <span className="text-arc-400">({fmt(streams.total?.lifetime.net ?? 0)})</span>}
            </div>
          </div>
        </section>

        {/* L2 — Substrate (agents) */}
        <section className="glass rounded-lg px-4 py-3 text-xs">
          <button
            type="button"
            onClick={() => setSubstrateOpen((o) => !o)}
            className="label-mercurial mb-2 block text-left"
          >
            substrate — {agents.length} agents · {activeCount} active {substrateOpen ? '▾' : '▸'}
          </button>
          {substrateOpen && (
            <ul className="flex max-h-64 flex-col gap-1 overflow-y-auto">
              {[...agents].sort((a, b) => a.id.localeCompare(b.id)).map((a) => {
                const chain = chains[a.id];
                const lastOp = chain?.ops[chain.ops.length - 1] ?? 'idle';
                const active = chain?.lastEventAt && now - new Date(chain.lastEventAt).getTime() < ACTIVE_WINDOW_MS;
                return (
                  <li key={a.id} className="flex items-center gap-2 text-mercury-500">
                    <StatusDot color={active ? 'arc' : 'mercury'} glow={!!active} />
                    <span className="text-mercury-300">{a.id}</span>
                    <span className="text-[10px] text-mercury-600">{lastOp}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {/* L1 — Clock */}
        <section className="glass rounded-lg px-4 py-3 text-xs text-mercury-500">
          <div className="label-mercurial mb-1">clock</div>
          cron → vera → triggers → agents → logs · last pass {lastPass ? new Date(lastPass).toLocaleTimeString() : 'never'}
        </section>

      </div>
    </div>
  );
});
