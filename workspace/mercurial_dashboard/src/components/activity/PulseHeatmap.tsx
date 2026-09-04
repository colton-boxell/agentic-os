import { memo, useMemo } from 'react';
import { palette } from '../../theme/tokens';
import type { HeatmapBucket } from './activityData';

const CELL = 14;
const GAP = 2;
const LEFT_PAD = 44;

/** Day (row) x hour-of-day (column) grid of run_start counts. */
export const PulseHeatmap = memo(function PulseHeatmap({
  buckets,
  days,
}: {
  buckets: HeatmapBucket[];
  days: number;
}) {
  const { dates, grid, max } = useMemo(() => {
    const today = new Date();
    const dateList: string[] = [];
    for (let i = days - 1; i >= 0; i--) {
      const d = new Date(today);
      d.setDate(d.getDate() - i);
      dateList.push(d.toISOString().slice(0, 10));
    }
    const map = new Map<string, number>();
    let m = 0;
    for (const b of buckets) {
      map.set(`${b.date}:${b.hour}`, b.count);
      if (b.count > m) m = b.count;
    }
    return { dates: dateList, grid: map, max: m || 1 };
  }, [buckets, days]);

  const width = LEFT_PAD + 24 * (CELL + GAP);
  const height = dates.length * (CELL + GAP);

  return (
    <svg width={width} height={height} className="overflow-visible">
      {dates.map((date, row) => (
        <text
          key={date}
          x={LEFT_PAD - 6}
          y={row * (CELL + GAP) + CELL - 3}
          textAnchor="end"
          className="fill-mercury-500"
          fontSize={9}
          fontWeight={200}
        >
          {date.slice(5)}
        </text>
      ))}
      {dates.map((date, row) =>
        Array.from({ length: 24 }, (_, hour) => {
          const count = grid.get(`${date}:${hour}`) ?? 0;
          const alpha = count === 0 ? 0.04 : 0.15 + 0.85 * (count / max);
          return (
            <rect
              key={`${date}:${hour}`}
              x={LEFT_PAD + hour * (CELL + GAP)}
              y={row * (CELL + GAP)}
              width={CELL}
              height={CELL}
              rx={2}
              fill={palette.arc[500]}
              fillOpacity={alpha}
            >
              <title>{`${date} ${hour}:00 — ${count} run${count === 1 ? '' : 's'}`}</title>
            </rect>
          );
        }),
      )}
    </svg>
  );
});

export default PulseHeatmap;
