import { Suspense, lazy } from 'react';

const GraphHub = lazy(() => import('./GraphHub/GraphHub'));

export function HubSwitch() {
  return (
    <Suspense fallback={<div className="h-[420px] w-full" />}>
      <div className="h-[420px] w-full">
        <GraphHub />
      </div>
    </Suspense>
  );
}
