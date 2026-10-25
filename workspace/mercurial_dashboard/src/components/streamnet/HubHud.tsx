import { memo, useMemo } from 'react';
import type { PipelineDay, PipelineResponse } from './streamNetData';
import { PIPELINE_STAGE_IDS } from './streamNetData';
import { palette } from '../../theme/tokens';

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

function num(v: unknown): number | null {
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v);
  return null;
}

const CRM_STAGE_ORDER = ['lead', 'cleared', 'compliant', 'specced', 'built', 'deployed', 'earning'];

// ── completion grid (14 days x 9 stages), same idiom as activity/PulseHeatmap.tsx ──

const CELL = 12;
const GAP = 2;
const LEFT_PAD = 68;

function CompletionGrid({ days }: { days: PipelineDay[] }) {
  const width = LEFT_PAD + PIPELINE_STAGE_IDS.length * (CELL + GAP);
  const height = days.length * (CELL + GAP);
  return (
    <svg width={width} height={height} className="overflow-visible">
      {days.map((d, row) => (
        <text key={d.date} x={LEFT_PAD - 6} y={row * (CELL + GAP) + CELL - 2} textAnchor="end"
          className="fill-mercury-500" fontSize={8} fontWeight={200}>
          {d.date.slice(5)}
        </text>
      ))}
      {PIPELINE_STAGE_IDS.map((id, col) => (
        <text key={id} x={LEFT_PAD + col * (CELL + GAP) + CELL / 2} y={-4} textAnchor="middle"
          className="fill-mercury-500" fontSize={7} fontWeight={200}>
          {id.slice(0, 3)}
        </text>
      ))}
      {days.map((d, row) =>
        PIPELINE_STAGE_IDS.map((id, col) => {
          const s = d.stages[id];
          const fill = s?.ok ? palette.arc[500] : palette.mercury[500];
          const opacity = s?.ok ? 0.8 : 0.08;
          return (
            <rect key={`${d.date}:${id}`} x={LEFT_PAD + col * (CELL + GAP)} y={row * (CELL + GAP)}
              width={CELL} height={CELL} rx={2} fill={fill} fillOpacity={opacity}>
              <title>{`${d.date} ${id}: ${s?.ok ? (s.detail ?? 'done') : 'missing'}`}</title>
            </rect>
          );
        }),
      )}
    </svg>
  );
}

// ── 7-day views sparkline ──────────────────────────────────────────────────

function ViewsSparkline({ days }: { days: PipelineDay[] }) {
  const last7 = days.slice(-7);
  const counts = last7.map((d) => d.stages.views?.count ?? 0);
  const max = Math.max(1, ...counts);
  const w = 120, h = 28, step = w / Math.max(1, counts.length - 1);
  const points = counts.map((c, i) => `${i * step},${h - (c / max) * h}`).join(' ');
  return (
    <svg width={w} height={h} className="overflow-visible">
      <polyline points={points} fill="none" stroke={palette.arc[400]} strokeWidth={1.5} />
      {counts.map((c, i) => (
        <circle key={i} cx={i * step} cy={h - (c / max) * h} r={1.5} fill={palette.arc[400]}>
          <title>{`${last7[i].date}: ${c} chinook views`}</title>
        </circle>
      ))}
    </svg>
  );
}

// ── main HUD ──────────────────────────────────────────────────────────────

interface HubHudProps {
  pipeline: PipelineResponse;
  selectedStageId: string | null;
  streamnet: { crm: unknown; traffic: unknown; gates: unknown; rules: unknown };
}

/**
 * DOM overlay outside the <Canvas> — everything that needs to be actually
 * read as numbers, not inferred from a glowing point. Selected-stage
 * inspector, leading indicators (views/GA4/CRM/gates — revenue reads
 * honestly at $0 until a real sale lands), rules traffic lights, and the
 * 14-day completion grid.
 */
const HubHud = memo(function HubHud({ pipeline, selectedStageId, streamnet }: HubHudProps) {
  const selected = pipeline.stages.find((s) => s.id === selectedStageId);

  const ga4 = isRecord(streamnet.traffic) && isRecord(streamnet.traffic.ga4) ? streamnet.traffic.ga4 : null;
  const gates = isRecord(streamnet.gates) ? streamnet.gates : null;
  const crm = isRecord(streamnet.crm) ? streamnet.crm : null;
  const rules = Array.isArray(streamnet.rules) ? streamnet.rules : [];
  const ruleCounts = useMemo(() => {
    const c = { green: 0, amber: 0, red: 0 };
    for (const r of rules) {
      const light = isRecord(r) ? String(r.light) : '';
      if (light === 'green' || light === 'amber' || light === 'red') c[light]++;
    }
    return c;
  }, [rules]);

  const revenueTotal = pipeline.days.reduce((sum, d) => {
    const detail = d.stages.revenue?.detail ?? '';
    const m = /([\d.]+)$/.exec(detail);
    return sum + (m ? Number(m[1]) : 0);
  }, 0);

  const crmTotal = crm ? Object.values(crm).reduce((s: number, v) => s + (num(v) ?? 0), 0) : 0;
  const leadCount = crm ? (num(crm.lead) ?? 0) : 0;

  return (
    <div
      className="glass-deep"
      style={{
        position: 'absolute', bottom: 10, left: 10, right: 10,
        display: 'flex', gap: 20, padding: '10px 16px', overflowX: 'auto',
        fontSize: 11, color: palette.mercury[300], pointerEvents: 'auto',
      }}
    >
      <div style={{ minWidth: 160 }}>
        <div className="label-mercurial">{selected ? selected.label : 'pipeline'}</div>
        {selected ? (
          <>
            <div style={{ color: palette.mercury[100] }}>
              {selected.ok ? (selected.detail ?? 'done') : 'no evidence today'}
            </div>
            {selected.at && <div style={{ opacity: 0.6 }}>{new Date(selected.at).toLocaleTimeString()}</div>}
            {selected.agents.length > 0 && (
              <div style={{ opacity: 0.6 }}>{selected.agents.join(', ')}</div>
            )}
          </>
        ) : (
          <div style={{ opacity: 0.6 }}>click a stage marker</div>
        )}
      </div>

      <div style={{ minWidth: 110 }}>
        <div className="label-mercurial">views (7d)</div>
        <ViewsSparkline days={pipeline.days} />
      </div>

      <div style={{ minWidth: 130 }}>
        <div className="label-mercurial">ga4 (30d)</div>
        <div style={{ color: palette.mercury[100] }}>
          {ga4 ? `${num(ga4.sessions) ?? 0} sessions · ${num(ga4.pageviews) ?? 0} views` : 'no snapshot yet'}
        </div>
      </div>

      <div style={{ minWidth: 130 }}>
        <div className="label-mercurial">crm ({leadCount} lead)</div>
        <div style={{ color: palette.mercury[100] }}>
          {crm
            ? CRM_STAGE_ORDER.filter((s) => (num(crm[s]) ?? 0) > 0).map((s) => `${s} ${num(crm[s])}`).join(' · ') || `${crmTotal} deals`
            : 'no deals yet'}
        </div>
      </div>

      <div style={{ minWidth: 120 }}>
        <div className="label-mercurial">content gates</div>
        <div style={{ color: palette.mercury[100] }}>
          {gates
            ? `streak ${num(gates.consecutive_daily_days) ?? 0}/${num(gates.daily_streak_target) ?? 14} · weekly ${gates.weekly_unlocked ? 'unlocked' : 'locked'}`
            : 'no data'}
        </div>
      </div>

      <div style={{ minWidth: 90 }}>
        <div className="label-mercurial">revenue (14d)</div>
        <div style={{ color: palette.mercury[100] }}>${revenueTotal.toFixed(2)}</div>
      </div>

      <div style={{ minWidth: 90 }}>
        <div className="label-mercurial">rules</div>
        <div>
          <span style={{ color: palette.arc[500] }}>{ruleCounts.green}</span>{' · '}
          <span style={{ color: palette.volt[500] }}>{ruleCounts.amber}</span>{' · '}
          <span style={{ color: palette.ember[600] }}>{ruleCounts.red}</span>
        </div>
      </div>

      <div>
        <div className="label-mercurial">14d completion</div>
        <CompletionGrid days={pipeline.days} />
      </div>
    </div>
  );
});

export default HubHud;
