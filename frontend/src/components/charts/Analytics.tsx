import React from 'react';
import { useNavigate } from 'react-router-dom';

import { UserCell } from '@/components/attendance/UserCell';
import { Legend } from '@/components/charts/ChartCard';
import { ATTENDANCE_THRESHOLD, pct, useChartColors } from '@/components/charts/theme';
import { Tooltip } from '@/components/ui/Tooltip';
import { STREAK_ALERT } from '@/config/runtime';
import { useTheme } from '@/hooks/useTheme';
import type { LectureOutcome, Projection, SlotPoint, StudentStanding } from '@/types';
import { formatDate, formatTime, getIconComponent } from '@/utils';

export { STREAK_ALERT };

/** "You can miss 2 more lectures" / "Attend the next 4 in a row to reach 75%". */
export function projectionText(p: Projection, who: 'you' | 'they' = 'you'): string | null {
  const subject = who === 'you' ? 'You' : 'They';
  if (p.can_miss != null) {
    return p.can_miss === 0
      ? `${subject} can't miss the next lecture and stay at ${ATTENDANCE_THRESHOLD}%`
      : `${subject} can miss ${p.can_miss} more lecture${p.can_miss === 1 ? '' : 's'} and stay at ${ATTENDANCE_THRESHOLD}%`;
  }
  if (p.need_in_a_row != null) {
    return `Attend the next ${p.need_in_a_row} lecture${p.need_in_a_row === 1 ? '' : 's'} in a row to reach ${ATTENDANCE_THRESHOLD}%`;
  }
  return null;
}

const OUTCOME_LABEL = { present: 'Present', incomplete: 'Left early (no final scan)', absent: 'Absent' } as const;

/** One cell per held lecture, oldest first, coloured by the outcome (legend below). */
export const LectureStrip: React.FC<{ lectures: LectureOutcome[]; onOpen?: (sessionId: string) => void }> = ({ lectures, onOpen }) => {
  const c = useChartColors();
  const color = { present: c.present, incomplete: c.incomplete, absent: c.absent };
  if (!lectures.length) return <p className="text-sm text-base-content/60">No lectures held yet.</p>;
  return (
    <div>
      <ol className="flex flex-wrap gap-0.5" aria-label="Lecture by lecture">
        {lectures.map((l) => (
          <li key={l.session_id}>
            <Tooltip
              tip={`${formatDate(l.started_at)}, ${formatTime(l.started_at)} — ${OUTCOME_LABEL[l.outcome]}${l.checkin_minutes != null ? ` · checked in after ${l.checkin_minutes} min` : ''} · class ${pct(l.lecture_rate)}`}
              position="top"
            >
              <span
                role={onOpen ? 'button' : 'img'}
                tabIndex={onOpen ? 0 : undefined}
                aria-label={`${formatDate(l.started_at)}: ${OUTCOME_LABEL[l.outcome]}`}
                onClick={onOpen ? () => onOpen(l.session_id) : undefined}
                onKeyDown={onOpen ? (e) => e.key === 'Enter' && onOpen(l.session_id) : undefined}
                className={`block h-7 w-4 rounded-sm ${onOpen ? 'cursor-pointer hover:opacity-80' : ''}`}
                style={{ background: color[l.outcome] }}
              />
            </Tooltip>
          </li>
        ))}
      </ol>
      <div className="mt-2">
        <Legend
          items={[
            { label: 'Present', color: c.present },
            { label: 'Left early', color: c.incomplete },
            { label: 'Absent', color: c.absent },
          ]}
        />
      </div>
    </div>
  );
};

/** Ranked meter list of students (one course or several), streak + projection, opens the student. */
export const StandingList: React.FC<{
  rows: StudentStanding[];
  showCourse?: boolean;
  /** Where clicking a row goes (the student's page), if anywhere. */
  hrefFor?: (row: StudentStanding) => string;
  maxHeight?: string;
}> = ({ rows, showCourse = true, hrefFor, maxHeight = 'max-h-[26rem]' }) => {
  const c = useChartColors();
  const navigate = useNavigate();
  return (
    <ul className={`${maxHeight} divide-y divide-base-300 overflow-y-auto pr-1`}>
      {rows.map((r) => {
        const ok = r.percentage >= ATTENDANCE_THRESHOLD;
        const href = hrefFor?.(r);
        const projection = projectionText(r.projection, 'they');
        return (
          <li
            key={`${r.student.id}:${r.offering_id}`}
            className={`flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg px-1 py-2.5 ${href ? 'cursor-pointer hover:bg-base-200' : ''}`}
            role={href ? 'link' : undefined}
            tabIndex={href ? 0 : undefined}
            onClick={href ? () => navigate(href) : undefined}
            onKeyDown={href ? (e) => e.key === 'Enter' && navigate(href) : undefined}
          >
            <div className="min-w-0 basis-full sm:basis-0 sm:flex-1">
              <UserCell name={r.student.name} email={r.student.email} avatarUrl={r.student.avatar_url} />
            </div>
            <div className="flex items-center gap-1.5">
              {showCourse && <span className="badge badge-ghost badge-sm font-medium">{r.course_code}</span>}
              {r.current_streak >= STREAK_ALERT && (
                <span className="badge badge-error badge-soft badge-sm gap-1" title={`Missed the last ${r.current_streak} lectures`}>
                  {getIconComponent('AlertTriangle', 12)} {r.current_streak} missed in a row
                </span>
              )}
            </div>
            <div className="min-w-0 flex-1 sm:w-56 sm:flex-none">
              <div className="flex items-baseline justify-between text-xs">
                <span className="font-semibold text-base-content">{pct(r.percentage)}</span>
                <span className="text-base-content/60">
                  {r.attended}/{r.held}
                  {r.incomplete ? ` · ${r.incomplete} left early` : ''}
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
                <div className="h-full rounded-full" style={{ width: `${r.percentage}%`, background: ok ? c.present : c.absent }} />
                <span aria-hidden className="absolute -top-0.5 h-2.5 w-px bg-base-content/50" style={{ left: `${ATTENDANCE_THRESHOLD}%` }} />
              </div>
              {projection && <p className="mt-1 text-[11px] leading-snug text-base-content/60">{projection}</p>}
            </div>
          </li>
        );
      })}
    </ul>
  );
};

// Sequential blue ramp (dataviz reference), light -> dark = low -> high. Dark mode runs it the other way.
const RAMP = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#184f95'];
const BINS = [50, 60, 70, 80, 90]; // rate edges between the six steps
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** Attendance rate by weekday x start hour, with a ramp key. */
export const SlotHeatmap: React.FC<{ slots: SlotPoint[] }> = ({ slots }) => {
  const dark = useTheme((s) => s.currentTheme.isDark);
  const ramp = dark ? [...RAMP].reverse() : RAMP;
  const step = (rate: number) => BINS.filter((b) => rate >= b).length;
  const days = [...new Set(slots.map((s) => s.weekday))].sort();
  const hours = [...new Set(slots.map((s) => s.hour))].sort((a, b) => a - b);
  const at = new Map(slots.map((s) => [`${s.weekday}:${s.hour}`, s]));
  const hourLabel = (h: number) => `${((h + 11) % 12) + 1}${h < 12 ? 'am' : 'pm'}`;
  return (
    <div className="overflow-x-auto">
      <div className="inline-grid gap-1" style={{ gridTemplateColumns: `3rem repeat(${hours.length}, minmax(3.5rem, 1fr))` }}>
        <span />
        {hours.map((h) => (
          <span key={h} className="text-center text-[11px] text-base-content/60">
            {hourLabel(h)}
          </span>
        ))}
        {days.map((d) => (
          <React.Fragment key={d}>
            <span className="self-center text-xs text-base-content/70">{DAYS[d]}</span>
            {hours.map((h) => {
              const s = at.get(`${d}:${h}`);
              if (!s) return <span key={h} className="h-10 rounded bg-base-200/60" aria-hidden />;
              const i = step(s.rate);
              const fill = ramp[i];
              const light = dark ? i >= 3 : i <= 2;
              return (
                <span
                  key={h}
                  className="flex h-10 flex-col items-center justify-center rounded text-[11px] leading-tight font-semibold"
                  style={{ background: fill, color: light ? '#0b0b0b' : '#ffffff' }}
                  title={`${DAYS[d]} ${hourLabel(h)}: ${pct(s.rate)} over ${s.lectures} lecture${s.lectures === 1 ? '' : 's'}`}
                  aria-label={`${DAYS[d]} ${hourLabel(h)}: ${pct(s.rate)}`}
                >
                  {Math.round(s.rate)}%
                  <span className="font-normal opacity-80">{s.lectures}×</span>
                </span>
              );
            })}
          </React.Fragment>
        ))}
      </div>
      <div className="mt-3 flex items-center gap-2 text-[11px] text-base-content/60" aria-hidden>
        <span>&lt;{BINS[0]}%</span>
        <span className="flex">
          {ramp.map((r) => (
            <span key={r} className="h-2.5 w-6" style={{ background: r }} />
          ))}
        </span>
        <span>≥{BINS[BINS.length - 1]}%</span>
        <span className="ml-2">· N× = lectures in that slot</span>
      </div>
    </div>
  );
};
