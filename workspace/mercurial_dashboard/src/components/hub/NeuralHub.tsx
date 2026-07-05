import { memo, useEffect } from 'react';
import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs, stateColor, stateGlow } from '../../theme/tokens';
import { LiquidCore } from './LiquidCore';

/**
 * Central Neural Hub — the agent's current focus/state made visible.
 *
 * Motion architecture (the pattern every animated component follows):
 *   store.activityLevel → motion value → spring → transforms.
 * The spring runs outside the React render loop, so a burst of SSE updates
 * moves the hub fluidly at 60fps without a single re-render of this tree.
 */
export const NeuralHub = memo(function NeuralHub() {
  const veraState = useMercurial((s) => s.veraState);
  const activityLevel = useMercurial((s) => s.activityLevel);
  const lastPass = useMercurial((s) => s.lastPass);
  const triggersToday = useMercurial((s) => s.triggersToday);

  // Raw activity feeds a motion value; the molten spring smooths it.
  const activity = useMotionValue(0);
  const smoothed = useSpring(activity, springs.molten);
  useEffect(() => {
    activity.set(activityLevel);
  }, [activityLevel, activity]);

  // Breathing: scale 1 → 1.06 and glow radius grow with smoothed activity.
  const scale = useTransform(smoothed, [0, 1], [1, 1.06]);
  const glowOpacity = useTransform(smoothed, [0, 1], [0.35, 0.9]);
  const ringRotate = useTransform(smoothed, [0, 1], [0, 45]);

  const color = stateColor[veraState];
  const glow = stateGlow[veraState];

  return (
    <div className="relative flex flex-col items-center justify-center py-10">
      {/* Outer glow halo — pure opacity/scale animation, GPU-composited */}
      <motion.div
        aria-hidden
        className="absolute h-72 w-72 rounded-full blur-3xl"
        style={{ backgroundColor: glow, opacity: glowOpacity, scale }}
      />

      {/* State ring — rotates faster as activity rises */}
      <motion.div
        className="absolute h-64 w-64 rounded-full border"
        style={{ borderColor: color, opacity: 0.25, rotate: ringRotate, scale }}
        animate={{ rotate: 360 }}
        transition={{ duration: 40, repeat: Infinity, ease: 'linear' }}
      >
        {/* Orbital marker */}
        <div
          className="absolute -top-1 left-1/2 h-2 w-2 -translate-x-1/2 rounded-full"
          style={{ backgroundColor: color, boxShadow: `0 0 12px ${glow}` }}
        />
      </motion.div>

      {/* The hub body — liquid glass over the metaball canvas */}
      <motion.div
        className="glass-deep relative flex h-56 w-56 items-center justify-center overflow-hidden rounded-full"
        style={{ scale }}
        transition={springs.molten}
      >
        <LiquidCore state={veraState} activity={activityLevel} />
        <div className="pointer-events-none relative z-10 text-center">
          <div className="label-mercurial mb-1">vera</div>
          <motion.div
            key={veraState}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={springs.fluid}
            className="text-2xl font-thin tracking-mercurial text-mercury-100"
          >
            {veraState}
          </motion.div>
        </div>
      </motion.div>

      {/* Vitals strip */}
      <div className="mt-8 flex gap-10 text-center">
        <Vital label="last pass" value={lastPass ? timeAgo(lastPass) : '—'} />
        <Vital label="triggers today" value={String(triggersToday)} />
      </div>
    </div>
  );
});

function Vital({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="label-mercurial">{label}</div>
      <div className="mt-1 text-sm font-extralight text-mercury-200">{value}</div>
    </div>
  );
}

function timeAgo(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return 'now';
  if (mins < 60) return `${mins}m ago`;
  return `${Math.floor(mins / 60)}h ${mins % 60}m ago`;
}
