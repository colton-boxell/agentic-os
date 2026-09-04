import { memo, useEffect, useState } from 'react';
import { fetchActivity } from './activityData';
import type { ActivityResponse } from './activityData';
import { PulseHeatmap } from './PulseHeatmap';
import { RunSwimlane } from './RunSwimlane';

const POLL_MS = 30000;

function relativeAge(ts: string | null): string {
  if (!ts) return 'never';
  const ms = Date.now() - Date.parse(ts);
  if (ms < 60_000) return 'just now';
  if (ms < 3_600_000) return `${Math.round(ms / 60_000)}m ago`;
  if (ms < 86_400_000) return `${Math.round(ms / 3_600_000)}h ago`;
  return `${Math.round(ms / 86_400_000)}d ago`;
}

/** Agents-tab "activity" mode: pulse heatmap + run swimlane + per-agent stats, fed by /api/activity. */
export const ActivityPanel = memo(function ActivityPanel() {
  const [data, setData] = useState<ActivityResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const d = await fetchActivity();
        if (!cancelled) {
          setData(d);
          setError(false);
        }
      } catch {
        if (!cancelled) setError(true);
      }
    };
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  if (error && !data) {
    return <p className="text-xs font-extralight text-ember-400">activity data unavailable</p>;
  }
  if (!data) {
    return <p className="text-xs font-extralight text-mercury-600">loading activity…</p>;
  }

  return (
    <div className="space-y-6 overflow-y-auto p-1">
      <section>
        <div className="label-mercurial mb-2">pulse — last {data.heatmapDays}d</div>
        <PulseHeatmap buckets={data.heatmap} days={data.heatmapDays} />
      </section>

      <section>
        <div className="label-mercurial mb-2">runs — last {data.swimlaneHours}h</div>
        <RunSwimlane runs={data.runs} hours={data.swimlaneHours} />
      </section>

      <section>
        <div className="label-mercurial mb-2">agent stats — last {data.statsDays}d</div>
        <table className="w-full text-left text-[11px] font-extralight text-mercury-300">
          <thead>
            <tr className="text-mercury-600">
              <th className="pb-1 pr-4 font-normal">agent</th>
              <th className="pb-1 pr-4 font-normal">runs</th>
              <th className="pb-1 pr-4 font-normal">errors</th>
              <th className="pb-1 pr-4 font-normal">median</th>
              <th className="pb-1 font-normal">last run</th>
            </tr>
          </thead>
          <tbody>
            {data.agentStats.map((s) => (
              <tr key={s.agent} className="border-t border-white/[0.04]">
                <td className="py-1 pr-4 text-mercury-100">{s.agent}</td>
                <td className="py-1 pr-4">{s.runCount}</td>
                <td className={`py-1 pr-4 ${s.errorRate > 0 ? 'text-ember-400' : ''}`}>
                  {(s.errorRate * 100).toFixed(0)}%
                </td>
                <td className="py-1 pr-4">
                  {s.medianDurationS === null ? '—' : `${s.medianDurationS.toFixed(1)}s`}
                </td>
                <td className="py-1">{relativeAge(s.lastRunTs)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
});

export default ActivityPanel;
