import React from 'react';

import { UserCell } from '@/components/attendance/UserCell';
import { ATTENDANCE_THRESHOLD, pct, useChartColors } from '@/components/charts/theme';
import type { StudentStanding } from '@/types';

/** Meter list: one row per student/course under the requirement, lowest first. */
export const AtRiskList: React.FC<{ rows: StudentStanding[]; showCourse?: boolean }> = ({ rows, showCourse = true }) => {
  const c = useChartColors();
  return (
    <ul className="max-h-[26rem] divide-y divide-base-300 overflow-y-auto pr-1">
      {rows.map((r) => (
        <li key={`${r.student.id}:${r.offering_id}`} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5">
          <div className="min-w-0 basis-full sm:basis-0 sm:flex-1">
            <UserCell name={r.student.name} email={r.student.email} avatarUrl={r.student.avatar_url} />
          </div>
          {showCourse && <span className="badge badge-ghost badge-sm font-medium">{r.course_code}</span>}
          <div className="min-w-0 flex-1 sm:w-48 sm:flex-none">
            <div className="flex items-baseline justify-between text-xs">
              <span className="font-semibold text-base-content">{pct(r.percentage)}</span>
              <span className="text-base-content/60">
                {r.attended}/{r.held}
                {r.incomplete ? ` · ${r.incomplete} incomplete` : ''}
              </span>
            </div>
            <div
              className="relative mt-1 h-1.5 rounded-full bg-base-200"
              role="meter"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={r.percentage}
              aria-label={`${r.student.name} ${r.course_code}: ${pct(r.percentage)}`}
            >
              <div className="h-full rounded-full" style={{ width: `${r.percentage}%`, background: c.absent }} />
              <span aria-hidden className="absolute -top-0.5 h-2.5 w-px bg-base-content/50" style={{ left: `${ATTENDANCE_THRESHOLD}%` }} />
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
};
