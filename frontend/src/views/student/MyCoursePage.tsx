import { useMemo } from 'react';
import { useParams } from 'react-router-dom';

import { attendanceApi } from '@/api';
import { PageHeader } from '@/components/attendance';
import { LectureStrip, projectionText, STREAK_ALERT } from '@/components/charts/Analytics';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { SegmentedBar, ThresholdMeter } from '@/components/charts/Figures';
import { countColumns, dateLabel } from '@/components/charts/options';
import { pct, useChartColors } from '@/components/charts/theme';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { useApiQuery } from '@/hooks/useApiQuery';
import { formatDate, formatTime, getIconComponent } from '@/utils';

const OUTCOME = { present: 'Present', incomplete: 'Left early', absent: 'Absent' } as const;
const OUTCOME_BADGE = { present: 'badge-success', incomplete: 'badge-warning', absent: 'badge-error' } as const;

/** A student's own standing in one course: every held lecture, including missed ones. */
export default function MyCoursePage() {
  const { offeringId = '' } = useParams();
  const c = useChartColors();
  const { data, loading, error } = useApiQuery(`stats:mycourse:${offeringId}`, () => attendanceApi.myCourse(offeringId), {
    tags: ['attendance'],
  });
  const arrivals = useMemo(
    () =>
      (data?.lectures ?? [])
        .filter((l) => l.checkin_minutes != null)
        .map((l) => ({ label: dateLabel(l.started_at.slice(0, 10)), value: l.checkin_minutes ?? 0, detail: `${formatDate(l.started_at)} · ${OUTCOME[l.outcome]}` })),
    [data],
  );
  const arrivalOption = useMemo(() => countColumns(c, arrivals, 'Checked in after', 'minutes after the start'), [c, arrivals]);

  if (error) {
    return (
      <div className="p-4 sm:p-6">
        <PageHeader title="Course" back={{ to: '/student', label: 'Dashboard' }} />
        <Typography variant="body2" className="text-base-content/70">
          You're not enrolled in this course.
        </Typography>
      </div>
    );
  }
  if (loading || !data) return <div className="skeleton m-6 h-96" />;

  const projection = projectionText(data.projection, 'you', data.threshold);
  const below = data.held > 0 && data.percentage < data.threshold;

  return (
    <div className="p-4 sm:p-6">
      <PageHeader back={{ to: '/student', label: 'Dashboard' }} title={`${data.course_code} · ${data.course_name}`} description="Your attendance in this course." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card bordered className="shadow-sm">
          <CardBody className="gap-3">
            <CardTitle>{getIconComponent('TrendingUp', 20)} Your attendance</CardTitle>
            {data.held === 0 ? (
              <Typography variant="body2" className="py-6 text-center text-base-content/70">
                No lectures held yet.
              </Typography>
            ) : (
              <>
                <div className="flex items-baseline gap-2">
                  <span className="text-5xl font-bold">{pct(data.percentage)}</span>
                  <span className="text-sm text-base-content/70">
                    {data.present} of {data.held}
                  </span>
                </div>
                <ThresholdMeter value={data.percentage} okColor={c.present} lowColor={c.absent} threshold={data.threshold} />
                <Typography variant="caption" className="text-base-content/70">
                  Class average: <span className="font-semibold text-base-content">{pct(data.class_rate)}</span>
                </Typography>
                <SegmentedBar
                  label="Lecture outcomes"
                  parts={[
                    { label: 'Present', value: data.present, color: c.present },
                    { label: 'Left early', value: data.incomplete, color: c.incomplete },
                    { label: 'Absent', value: data.absent, color: c.absent },
                  ]}
                />
              </>
            )}
          </CardBody>
        </Card>

        <div className="flex flex-col gap-4 lg:col-span-2">
          {projection && (
            <Alert variant={below ? 'warning' : 'info'} icon={getIconComponent(below ? 'AlertTriangle' : 'Info', 20)}>
              {projection}.
            </Alert>
          )}
          {data.current_streak >= STREAK_ALERT && (
            <Alert variant="error" icon={getIconComponent('AlertTriangle', 20)}>
              You've missed the last {data.current_streak} lectures in a row.
            </Alert>
          )}
          <ChartCard title="Lecture by lecture" subtitle="Every lecture held so far, oldest first — hover for details">
            <LectureStrip lectures={data.lectures} />
          </ChartCard>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-2"
          title="When you checked in"
          subtitle="Minutes after each lecture started"
          empty={!arrivals.length}
          emptyText="You haven't checked in to a lecture yet."
          table={{ columns: ['Lecture', 'Minutes'], rows: arrivals.map((a) => [a.label, a.value]) }}
        >
          <EChart option={arrivalOption} label="Minutes after the start you checked in, per lecture" />
        </ChartCard>
        <ChartCard className="lg:col-span-3" title="All lectures" subtitle={`${data.held} held`} empty={!data.lectures.length} emptyText="No lectures held yet.">
          <div className="max-h-80 overflow-auto rounded-box border border-base-300">
            <ul className="divide-y divide-base-300 text-sm">
              {[...data.lectures].reverse().map((l) => (
                <li key={l.session_id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <span className="font-medium">
                    {formatDate(l.started_at)} <span className="text-base-content/70">{formatTime(l.started_at)}</span>
                  </span>
                  <span className="flex items-center gap-3 text-xs text-base-content/70">
                    {l.checkin_minutes != null && <span>checked in +{l.checkin_minutes} min</span>}
                    <span>class {pct(l.lecture_rate)}</span>
                    <span className={`badge badge-sm badge-outline ${OUTCOME_BADGE[l.outcome]}`}>{OUTCOME[l.outcome]}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </ChartCard>
      </div>
    </div>
  );
}
