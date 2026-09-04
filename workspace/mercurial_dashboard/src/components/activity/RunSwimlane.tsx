import { memo, useMemo } from 'react';
import { palette } from '../../theme/tokens';
import type { ActivityRun } from './activityData';

const ROW_H = 20;
const LEFT_PAD = 130;
const CHART_W = 640;
const MAX_AGENTS = 12;
const MIN_BAR_W = 2;

function outcomeColor(outcome: string): string {
  if (outcome === 'error') return palette.ember[500];
  if (outcome === 'ok') return palette.arc[500];
  return palette.volt[500]; // empty / skip
}

/** Agent rows x time — one bar per run, width = duration, color = outcome. */
export const RunSwimlane = memo(function RunSwimlane({
  runs,
  hours,
}: {
  runs: ActivityRun[];
  hours: number;
}) {
  const { agents, windowStartMs, windowEndMs } = useMemo(() => {
    const counts = new Map<string, number>();
    for (const r of runs) counts.set(r.agent, (counts.get(r.agent) ?? 0) + 1);
    const ranked = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, MAX_AGENTS).map(([a]) => a);
    const now = Date.now();
    return { agents: ranked, windowStartMs: now - hours * 3_600_000, windowEndMs: now };
  }, [runs, hours]);

  const span = Math.max(1, windowEndMs - windowStartMs);
  const height = agents.length * ROW_H;
  const width = LEFT_PAD + CHART_W;

  if (agents.length === 0) {
    return <p className="text-xs font-extralight text-mercury-600">no runs in the last {hours}h</p>;
  }

  return (
    <svg width={width} height={height} className="overflow-visible">
      {agents.map((agent, row) => (
        <text
          key={agent}
          x={LEFT_PAD - 8}
          y={row * ROW_H + ROW_H / 2 + 3}
          textAnchor="end"
          className="fill-mercury-300"
          fontSize={10}
          fontWeight={200}
        >
          {agent}
        </text>
      ))}
      {agents.map((agent, row) => (
        <rect
          key={`track-${agent}`}
          x={LEFT_PAD}
          y={row * ROW_H + 3}
          width={CHART_W}
          height={ROW_H - 6}
          rx={3}
          fill="white"
          fillOpacity={0.02}
        />
      ))}
      {runs.map((r) => {
        const row = agents.indexOf(r.agent);
        if (row === -1) return null;
        const startMs = Date.parse(r.start);
        const x = LEFT_PAD + Math.max(0, ((startMs - windowStartMs) / span) * CHART_W);
        const w = Math.max(MIN_BAR_W, (r.durationS * 1000 / span) * CHART_W);
        return (
          <rect
            key={r.runId}
            x={x}
            y={row * ROW_H + 3}
            width={w}
            height={ROW_H - 6}
            rx={1.5}
            fill={outcomeColor(r.outcome)}
            fillOpacity={0.85}
          >
            <title>{`${r.agent} — ${r.durationS.toFixed(1)}s — ${r.outcome} — ${r.start}`}</title>
          </rect>
        );
      })}
    </svg>
  );
});

export default RunSwimlane;
