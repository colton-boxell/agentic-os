import { memo } from 'react';

type DotColor = 'arc' | 'volt' | 'ember' | 'mercury';

interface StatusDotProps {
  color: DotColor;
  glow?: boolean;
  size?: 'sm' | 'xs';
  title?: string;
  className?: string;
}

const bgClass: Record<DotColor, string> = {
  arc: 'bg-arc-500',
  volt: 'bg-volt-500',
  ember: 'bg-ember-500',
  mercury: 'bg-mercury-500',
};

const glowClass: Record<DotColor, string> = {
  arc: 'shadow-glow-arc',
  volt: 'shadow-glow-volt',
  ember: 'shadow-glow-ember',
  mercury: '',
};

const sizeClass: Record<NonNullable<StatusDotProps['size']>, string> = {
  sm: 'h-2 w-2',
  xs: 'h-1.5 w-1.5',
};

/** A colored status indicator dot. Default size is `xs` (h-1.5 w-1.5). */
export const StatusDot = memo(function StatusDot({
  color,
  glow = false,
  size = 'xs',
  title,
  className,
}: StatusDotProps) {
  const classes = [
    'rounded-full shrink-0',
    sizeClass[size],
    bgClass[color],
    glow && glowClass[color],
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return <span className={classes} title={title} />;
});
