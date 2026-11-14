import React from 'react';

import { getIconComponent, type IconName } from '@/utils';

type Tone = 'primary' | 'secondary' | 'accent' | 'info' | 'success' | 'warning' | 'error';
const TONES: Record<Tone, string> = {
  primary: 'text-primary', secondary: 'text-secondary', accent: 'text-accent', info: 'text-info',
  success: 'text-success', warning: 'text-warning', error: 'text-error',
};

interface StatTileProps {
  title: string;
  value: React.ReactNode;
  icon: IconName;
  tone?: Tone;
  description?: React.ReactNode;
  loading?: boolean;
}

/** A single DaisyUI `stat` card (the template's Stats, one per tile for responsive grids). */
export const StatTile: React.FC<StatTileProps> = ({ title, value, icon, tone = 'primary', description, loading }) => (
  <div className="stats w-full overflow-hidden border border-base-300 bg-base-100 shadow-sm">
    <div className="stat min-w-0">
      <div className={`stat-figure ${TONES[tone]}`}>{getIconComponent(icon, 28)}</div>
      <div className="stat-title whitespace-normal">{title}</div>
      <div className="stat-value tabular text-3xl">{loading ? <span className="skeleton inline-block h-8 w-14" /> : value}</div>
      {description && <div className="stat-desc whitespace-normal">{description}</div>}
    </div>
  </div>
);

export const LiveCountBoard: React.FC<{ counts: { temporary: number; confirmed: number; expired: number }; vertical?: boolean }> = ({
  counts,
  vertical,
}) => (
  <div className={`grid gap-3 ${vertical ? 'grid-cols-1' : 'grid-cols-1 sm:grid-cols-3'}`}>
    <StatTile title="Checked in" value={counts.temporary} icon="Radio" tone="warning" description="Awaiting final scan" />
    <StatTile title="Confirmed" value={counts.confirmed} icon="BadgeCheck" tone="success" description="Present" />
    <StatTile title="Incomplete" value={counts.expired} icon="X" tone="error" description="Missed final scan" />
  </div>
);
