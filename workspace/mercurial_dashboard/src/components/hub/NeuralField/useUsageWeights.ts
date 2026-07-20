import { useEffect, useRef, useState } from 'react';
import { computeWeights, type UsageRow } from './weights';

export function useUsageWeights(): Map<string, number> {
  const [weights, setWeights] = useState<Map<string, number>>(new Map());
  const timer = useRef<number>();
  useEffect(() => {
    let closed = false;
    const poll = () =>
      fetch('/api/usage').then(r => r.json())
        .then((d: { usage: UsageRow[] }) => !closed && setWeights(computeWeights(d.usage ?? [], Date.now())))
        .catch(() => undefined);
    poll();
    timer.current = window.setInterval(poll, 60_000);
    return () => { closed = true; window.clearInterval(timer.current); };
  }, []);
  return weights;
}
