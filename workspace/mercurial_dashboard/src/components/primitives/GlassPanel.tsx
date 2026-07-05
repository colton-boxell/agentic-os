import { memo } from 'react';

interface GlassPanelProps {
  className?: string;
  children?: React.ReactNode;
}

/** Applies the `.glass` surface — max 2 backdrop-filter layers per stack. */
export const GlassPanel = memo(function GlassPanel({ className, children }: GlassPanelProps) {
  return <div className={`glass${className ? ` ${className}` : ''}`}>{children}</div>;
});

/** Deeper glass variant — `.glass-deep`. */
export const GlassDeep = memo(function GlassDeep({ className, children }: GlassPanelProps) {
  return <div className={`glass-deep${className ? ` ${className}` : ''}`}>{children}</div>;
});
