import { memo, useEffect } from 'react';
import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion';
import { useMercurial } from '../../state/store';
import { springs } from '../../theme/tokens';

/**
 * Environmental background — two soft gradient fields whose intensity tracks
 * system activity. Opacity-only animation; zero layout or paint cost beyond
 * the two composited layers.
 */
export const ReactiveField = memo(function ReactiveField() {
  const activityLevel = useMercurial((s) => s.activityLevel);

  const activity = useMotionValue(0);
  const smoothed = useSpring(activity, springs.molten);
  useEffect(() => {
    activity.set(activityLevel);
  }, [activityLevel, activity]);

  const arcOpacity = useTransform(smoothed, [0, 1], [0.1, 0.03]);
  const emberOpacity = useTransform(smoothed, [0, 1], [0.02, 0.14]);

  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
      {/* Idle field — cool arc-blue, fades as activity rises */}
      <motion.div
        className="absolute -left-40 -top-40 h-[60vh] w-[60vw] rounded-full blur-[120px]"
        style={{ backgroundColor: '#1B6FE8', opacity: arcOpacity }}
      />
      {/* Active field — ember heat rising from the lower right */}
      <motion.div
        className="absolute -bottom-40 -right-40 h-[55vh] w-[55vw] rounded-full blur-[140px]"
        style={{ backgroundColor: '#FF6B1A', opacity: emberOpacity }}
      />
    </div>
  );
});
