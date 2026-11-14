import React, { useState } from 'react';

import { Typography } from '@/components/Typography';
import { Card, CardBody } from '@/components/ui/Card';
import { getIconComponent } from '@/utils';

export interface LegendItem {
  label: string;
  color: string;
}

export interface TableView {
  columns: string[];
  rows: React.ReactNode[][];
}

interface ChartCardProps {
  title: string;
  subtitle?: React.ReactNode;
  legend?: LegendItem[];
  /** Same numbers as rows — the accessible / exact-value view of the chart. */
  table?: TableView;
  actions?: React.ReactNode;
  loading?: boolean;
  empty?: boolean;
  emptyText?: string;
  className?: string;
  children: React.ReactNode;
}

/** Swatch + name in text colours (identity is the swatch, never coloured text). */
export const Legend: React.FC<{ items: LegendItem[] }> = ({ items }) => (
  <ul className="flex flex-wrap items-center gap-x-4 gap-y-1" aria-label="Legend">
    {items.map((i) => (
      <li key={i.label} className="flex items-center gap-1.5 text-xs text-base-content/70">
        <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: i.color }} />
        {i.label}
      </li>
    ))}
  </ul>
);

/** A titled card holding one chart, with an optional legend and a chart/table switch. */
export const ChartCard: React.FC<ChartCardProps> = ({
  title,
  subtitle,
  legend,
  table,
  actions,
  loading,
  empty,
  emptyText = 'Nothing to show yet.',
  className = '',
  children,
}) => {
  const [view, setView] = useState<'chart' | 'table'>('chart');
  return (
    <Card bordered className={`min-w-0 shadow-sm ${className}`}>
      <CardBody className="gap-3 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <Typography variant="h6" className="font-semibold" component="h3">
              {title}
            </Typography>
            {subtitle && (
              <Typography variant="caption" className="text-base-content/60" component="div">
                {subtitle}
              </Typography>
            )}
          </div>
          <div className="flex items-center gap-2">
            {actions}
            {table && !empty && !loading && (
              <div className="join" role="group" aria-label="View as">
                {(['chart', 'table'] as const).map((v) => (
                  <button
                    key={v}
                    type="button"
                    aria-pressed={view === v}
                    aria-label={v === 'chart' ? 'Show chart' : 'Show table'}
                    className={`btn join-item btn-xs ${view === v ? 'btn-active' : 'btn-ghost'}`}
                    onClick={() => setView(v)}
                  >
                    {getIconComponent(v === 'chart' ? 'BarChart' : 'Table', 14)}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
        {legend && legend.length > 1 && !empty && !loading && <Legend items={legend} />}
        {loading ? (
          <div className="skeleton h-56 w-full" />
        ) : empty ? (
          <div className="flex h-40 items-center justify-center text-sm text-base-content/60">{emptyText}</div>
        ) : view === 'table' && table ? (
          <div className="max-h-72 overflow-auto rounded-box border border-base-300">
            <table className="table table-sm table-pin-rows">
              <thead>
                <tr>
                  {table.columns.map((c) => (
                    <th key={c}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="tabular">
                {table.rows.map((r, i) => (
                  <tr key={i}>
                    {r.map((cell, j) => (
                      <td key={j}>{cell}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          children
        )}
      </CardBody>
    </Card>
  );
};
