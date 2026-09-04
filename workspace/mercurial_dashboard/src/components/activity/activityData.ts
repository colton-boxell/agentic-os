// Shape mirrors server/activity.mjs::buildActivity's return value.

export interface HeatmapBucket {
  date: string; // YYYY-MM-DD
  hour: number; // 0-23
  count: number;
}

export interface ActivityRun {
  runId: string;
  agent: string;
  start: string; // ISO
  end: string; // ISO
  durationS: number;
  outcome: string;
}

export interface AgentActivityStats {
  agent: string;
  runCount: number;
  errorRate: number; // 0-1
  medianDurationS: number | null;
  lastRunTs: string | null;
}

export interface ActivityResponse {
  generatedAt: string;
  heatmapDays: number;
  swimlaneHours: number;
  statsDays: number;
  heatmap: HeatmapBucket[];
  runs: ActivityRun[];
  agentStats: AgentActivityStats[];
}

export async function fetchActivity(): Promise<ActivityResponse> {
  const res = await fetch('/api/activity');
  if (!res.ok) throw new Error(`activity fetch failed: ${res.status}`);
  return res.json();
}
