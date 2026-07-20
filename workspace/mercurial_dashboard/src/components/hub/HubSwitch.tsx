import { Suspense, lazy } from 'react';
import { useMercurial } from '../../state/store';
import { NeuralHub } from './NeuralHub';

const NeuralField = lazy(() => import('./NeuralField/NeuralField'));

export function HubSwitch() {
  const hubMode = useMercurial((s) => s.hubMode);
  const setHubMode = useMercurial((s) => s.setHubMode);
  return (
    <div className="relative">
      <button
        onClick={() => setHubMode(hubMode === '3d' ? 'orb' : '3d')}
        className="absolute right-3 top-3 z-20 rounded-lg border border-white/[0.06] bg-white/[0.03] px-2 py-1 text-[10px] font-light text-mercury-500 hover:text-mercury-300"
        title="toggle 3D field / orb"
      >
        {hubMode === '3d' ? 'orb' : '3d'}
      </button>
      {hubMode === 'orb'
        ? <NeuralHub />
        : <Suspense fallback={<NeuralHub />}><NeuralField /></Suspense>}
    </div>
  );
}
