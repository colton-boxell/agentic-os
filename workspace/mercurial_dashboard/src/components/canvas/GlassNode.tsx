import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';

const kindColor: Record<string, string> = {
  sensor:    'border-arc-500/40 text-arc-300',
  action:    'border-ember-500/40 text-ember-300',
  throttle:  'border-volt-500/40 text-volt-400',
  modifier:  'border-volt-500/30 text-volt-300',
  schedule:  'border-mercury-500/40 text-mercury-300',
  run_start: 'border-mercury-500/40 text-mercury-300',
  run_end:   'border-mercury-500/40 text-mercury-300',
  fetch:     'border-arc-500/40 text-arc-300',
  infer:     'border-volt-500/40 text-volt-400',
  emit:      'border-ember-500/40 text-ember-300',
  write:     'border-mercury-100/40 text-mercury-100',
};

/** Liquid-glass React Flow node — Mercurial rendering of a Vera rule element
 * for the Pipeline canvas. `pulsing` briefly highlights the node when a live
 * tool_call event lands on it. */
export const GlassNode = memo(function GlassNode({ data }: NodeProps) {
  const d = data as {
    label: string;
    kind: string;
    rule?: string;
    throttle?: number;
    // No current consumer — driven by the same tool_call stream as
    // lastToolCall in store.ts, unused since SignalChainCanvas was removed.
    pulsing?: boolean;
  };
  const tone = kindColor[d.kind] ?? kindColor.schedule;

  return (
    <div
      className={`glass-deep min-w-40 rounded-xl border px-4 py-2.5 transition-shadow duration-300 ${tone} ${
        d.pulsing ? 'shadow-glow-volt ring-1 ring-volt-400' : ''
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-mercury-500 !border-0 !h-2 !w-2" />
      <div className="label-mercurial">{d.kind}</div>
      <div className="mt-0.5 text-xs font-extralight text-mercury-100">{d.label}</div>
      {d.rule && (
        <div className="mt-1 truncate text-[9px] font-light text-mercury-600">{d.rule}</div>
      )}
      {typeof d.throttle === 'number' && (
        <div className="mt-0.5 text-[9px] font-light text-volt-500">throttle {d.throttle}m</div>
      )}
      <Handle type="source" position={Position.Right} className="!bg-mercury-500 !border-0 !h-2 !w-2" />
    </div>
  );
});
