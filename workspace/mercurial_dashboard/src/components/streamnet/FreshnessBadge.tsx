import { memo } from 'react';
import {
  classifyFreshnessList,
  type FreshnessEntry,
  type FreshnessState,
} from './freshnessBadge';
import { palette, stateColor } from '../../theme/tokens';

// idle=calm/fresh, sensing=due soon, error=stuck until bridge restart.
const STATE_COLOR: Record<FreshnessState, string> = {
  fresh: stateColor.idle,
  stale: stateColor.sensing,
  stuck: stateColor.error,
};

const STATE_TITLE: Record<FreshnessState, string> = {
  fresh: 'fresh',
  stale: 'stale — due for its next scheduled refresh',
  stuck: 'stuck — will not refresh until the bridge process restarts',
};

function isFreshnessEntry(v: unknown): v is FreshnessEntry {
  return typeof v === 'object' && v !== null && typeof (v as Record<string, unknown>).source === 'string';
}

/**
 * Small per-source age indicators, one per `/api/streamnet` freshness entry.
 * DOM overlay (not in the R3F Canvas) — same pattern as StreamNet.tsx's
 * loading/error divs: absolutely positioned over the canvas, not inside it.
 */
const FreshnessBadge = memo(function FreshnessBadge({ freshness }: { freshness: unknown }) {
  const entries = Array.isArray(freshness) ? freshness.filter(isFreshnessEntry) : [];
  if (entries.length === 0) return null;

  return (
    <div
      style={{
        position: 'absolute',
        top: 10,
        right: 10,
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        fontSize: 10,
        fontFamily: 'monospace',
        color: palette.mercury[300],
        pointerEvents: 'none',
        userSelect: 'none',
      }}
    >
      {classifyFreshnessList(entries).map((c) => (
        <div key={c.source} title={STATE_TITLE[c.state]} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <span
            style={{
              width: 6,
              height: 6,
              borderRadius: '50%',
              flex: '0 0 auto',
              background: STATE_COLOR[c.state],
            }}
          />
          <span>{c.source}</span>
        </div>
      ))}
    </div>
  );
});

export default FreshnessBadge;
