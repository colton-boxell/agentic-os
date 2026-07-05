import { memo } from 'react';

interface VitalProps {
  label: string;
  value: string;
}

/** Label + value pair rendered in the Mercurial type scale. */
export const Vital = memo(function Vital({ label, value }: VitalProps) {
  return (
    <div>
      <div className="label-mercurial">{label}</div>
      <div className="mt-1 text-sm font-extralight text-mercury-200">{value}</div>
    </div>
  );
});
