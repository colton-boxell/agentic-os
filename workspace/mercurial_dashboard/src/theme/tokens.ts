/**
 * Mercurial theme tokens — single source of truth shared by every component
 * and every swarm work package. Do not hardcode colors or spring configs in
 * components; import from here.
 */

export const palette = {
  abyss: { 950: '#0B0B0F', 900: '#0E0E14', 800: '#12121A', 700: '#1A1A22' },
  ember: { 400: '#FF8C42', 500: '#FF6B1A', 600: '#E5540A' },
  volt: { 400: '#FFDF3D', 500: '#FFD60A' },
  arc: { 400: '#54ABFF', 500: '#2E9BFF', 600: '#1B6FE8' },
  mercury: { 100: '#EEF1F6', 300: '#C9CDD6', 500: '#7E8492' },
} as const;

/** Agent/system state → color. idle=arc, sensing=volt, acting=ember. */
export type SystemState = 'idle' | 'sensing' | 'acting' | 'error';

export const stateColor: Record<SystemState, string> = {
  idle: palette.arc[500],
  sensing: palette.volt[500],
  acting: palette.ember[500],
  error: palette.ember[600],
};

export const stateGlow: Record<SystemState, string> = {
  idle: 'rgba(46,155,255,0.45)',
  sensing: 'rgba(255,214,10,0.4)',
  acting: 'rgba(255,107,26,0.45)',
  error: 'rgba(229,84,10,0.55)',
};

/** Framer Motion spring presets. */
export const springs = {
  /** Default UI motion — water-like settle. */
  fluid: { type: 'spring', stiffness: 120, damping: 18, mass: 0.9 } as const,
  /** Heavy liquid-metal drift — hub breathing, ribbon reflow. */
  molten: { type: 'spring', stiffness: 60, damping: 22, mass: 1.6 } as const,
  /** Crisp interactions — command veil, node snap. */
  snap: { type: 'spring', stiffness: 380, damping: 30, mass: 0.6 } as const,
};

/** Durations for non-spring transitions (opacity fades). */
export const fades = { fast: 0.15, base: 0.3, slow: 0.6 };
