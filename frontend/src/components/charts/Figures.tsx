import React from 'react';

import { Legend } from '@/components/charts/ChartCard';
import { ATTENDANCE_THRESHOLD, inkOn, pct } from '@/components/charts/theme';
import { getIconComponent } from '@/utils';

/** Attendance % against the requirement (a course's own, else the global one): fill + tick + state. */
export const ThresholdMeter: React.FC<{ value: number; okColor: string; lowColor: string; threshold?: number }> = ({
  value,
  okColor,
  lowColor,
  threshold = ATTENDANCE_THRESHOLD,
}) => {
  const ok = value >= threshold;
  return (
    <div>
      <div
        className="relative h-2.5 w-full rounded-full bg-base-200"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value}
        aria-label={`Attendance ${pct(value)}, ${threshold}% required`}
      >
        <div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${Math.min(100, value)}%`, background: ok ? okColor : lowColor }} />
        <span aria-hidden className="absolute -top-1 h-4.5 w-0.5 rounded bg-base-content/50" style={{ left: `${threshold}%` }} />
      </div>
      <div className="mt-2 flex items-center justify-between text-xs">
        <span className={`flex items-center gap-1 font-medium ${ok ? 'text-success' : 'text-error'}`}>
          {getIconComponent(ok ? 'CheckCircle' : 'AlertTriangle', 14)}
          {ok ? 'On track' : `Below ${threshold}%`}
        </span>
        <span className="text-base-content/70">{threshold}% required</span>
      </div>
    </div>
  );
};

export interface Part {
  label: string;
  value: number;
  color: string;
}

/** One whole split into parts (tall segmented bar): share printed where it fits, legend below. */
export const SegmentedBar: React.FC<{ parts: Part[]; label: string }> = ({ parts, label }) => {
  const total = parts.reduce((s, p) => s + p.value, 0);
  if (!total) return null;
  return (
    <div>
      <div className="flex h-7 w-full gap-0.5" role="img" aria-label={`${label}: ${parts.map((p) => `${p.label} ${p.value}`).join(', ')}`}>
        {parts
          .filter((p) => p.value > 0)
          .map((p) => {
            const share = (100 * p.value) / total;
            return (
              <div
                key={p.label}
                className="flex items-center overflow-hidden rounded px-2 text-xs font-semibold"
                style={{ width: `${share}%`, background: p.color, color: inkOn(p.color) }}
                title={`${p.label}: ${p.value} (${Math.round(share)}%)`}
              >
                {share >= 14 && `${Math.round(share)}%`}
              </div>
            );
          })}
      </div>
      <div className="mt-2">
        <Legend items={parts.map((p) => ({ label: `${p.label} · ${p.value}`, color: p.color }))} />
      </div>
    </div>
  );
};
