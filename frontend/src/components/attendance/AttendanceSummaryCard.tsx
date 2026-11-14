import React from 'react';

import { Typography } from '@/components/Typography';
import { Card, CardBody } from '@/components/ui/Card';
import { RadialProgress } from '@/components/ui/RadialProgress';
import type { CourseSummary } from '@/types';
import { formatPercent } from '@/utils';

const variantFor = (pct: number) => (pct >= 75 ? 'success' : pct >= 60 ? 'warning' : 'error');

export const AttendanceSummaryCard: React.FC<{ summary: CourseSummary }> = ({ summary }) => (
  <Card bordered className="shadow-sm">
    <CardBody className="flex-row items-center gap-4 p-5">
      {summary.lectures_held === 0 ? (
        <div className="flex size-16 shrink-0 items-center justify-center rounded-full border-4 border-base-300 text-sm font-semibold text-base-content/50">
          —
        </div>
      ) : (
        <RadialProgress value={summary.percentage} size="lg" variant={variantFor(summary.percentage)} thickness="6px" showValue={false}>
          <span className="tabular text-sm font-semibold">{formatPercent(summary.percentage)}</span>
        </RadialProgress>
      )}
      <div className="min-w-0">
        <Typography variant="caption" className="font-semibold tracking-wide text-base-content/60 uppercase">
          {summary.course_code}
        </Typography>
        <Typography variant="body1" className="truncate font-semibold">
          {summary.course_name}
        </Typography>
        <Typography variant="caption" className="text-base-content/60">
          {summary.lectures_held === 0
            ? 'No lectures held yet'
            : `Present in ${summary.confirmed} of ${summary.lectures_held} lecture${summary.lectures_held === 1 ? '' : 's'}`}
          {summary.expired > 0 && ` · ${summary.expired} incomplete`}
        </Typography>
      </div>
    </CardBody>
  </Card>
);
