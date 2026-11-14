import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';

import { attendanceApi, sessionsApi } from '@/api';
import { MyAttendanceTable, PageHeader, SessionStatusBadge } from '@/components/attendance';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { SegmentedBar, ThresholdMeter } from '@/components/charts/Figures';
import { dateLabel, percentTrend, rankedPercentBars } from '@/components/charts/options';
import { pct, useChartColors } from '@/components/charts/theme';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { LinkButton } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { POLL } from '@/config/env';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import { formatTime, getIconComponent } from '@/utils';

export default function StudentDashboard() {
  const user = useAuthStore((s) => s.user);
  const c = useChartColors();
  const navigate = useNavigate();
  const { data: live } = useApiQuery('sessions:live', () => sessionsApi.live({ size: 6 }), { pollMs: POLL.liveSessionsMs, tags: ['sessions'] });
  const { data: summary, loading: loadingSummary } = useApiQuery('attendance:summary', attendanceApi.summary, { tags: ['attendance'] });
  const { data: stats, loading: loadingStats } = useApiQuery('attendance:mystats', () => attendanceApi.myStats(12), { tags: ['attendance'] });
  const { data: recent, loading: loadingRecent } = useApiQuery('attendance:recent', () => attendanceApi.mine({ size: 5 }), { tags: ['attendance'] });

  const courses = useMemo(() => (summary ?? []).filter((s) => s.enrolled), [summary]);
  const totals = useMemo(() => {
    const held = courses.reduce((n, s) => n + s.lectures_held, 0);
    const present = courses.reduce((n, s) => n + s.confirmed, 0);
    const incomplete = courses.reduce((n, s) => n + s.expired + s.temporary, 0);
    return { held, present, incomplete, absent: Math.max(0, held - present - incomplete), rate: held ? (100 * present) / held : 0 };
  }, [courses]);

  const weekly = useMemo(
    () =>
      (stats?.weeks ?? [])
        // Start at the first week that had a lecture (e.g. skip the weeks before the semester began).
        .slice(Math.max(0, (stats?.weeks ?? []).findIndex((w) => w.held > 0)))
        .map((w) => ({
        label: dateLabel(w.week_start),
        value: w.held ? Math.round((1000 * w.present) / w.held) / 10 : null,
        detail: `present in ${w.present} of ${w.held}${w.incomplete ? `, left early from ${w.incomplete}` : ''}`,
        week: w,
      })),
    [stats],
  );
  const weeklyOption = useMemo(() => percentTrend(c, weekly, 'Weekly attendance'), [c, weekly]);
  // Same order as the ranked bars, so a bar's index maps back to its course.
  const heldCourses = useMemo(() => courses.filter((s) => s.lectures_held > 0).sort((a, b) => b.percentage - a.percentage), [courses]);
  const courseOption = useMemo(
    () =>
      rankedPercentBars(
        c,
        heldCourses.map((s) => ({ label: s.course_code, value: s.percentage, detail: `${s.confirmed} of ${s.lectures_held} lectures` })),
        'Attendance by course',
      ),
    [c, heldCourses],
  );

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title={`Hello, ${user?.name.split(' ')[0] ?? 'there'}`} description="Your attendance at a glance." />

      {!user?.has_active_device && (
        <Alert variant="warning" icon={getIconComponent('Smartphone', 20)} className="mb-6">
          <span className="flex flex-wrap items-center justify-between gap-3">
            Register your phone to mark attendance — only your registered device can.
            <LinkButton to="/student/device" size="sm">Register</LinkButton>
          </span>
        </Alert>
      )}

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
        <Card className="relative overflow-hidden bg-primary text-primary-content">
          <CardBody>
            <span aria-hidden className="absolute -right-10 -bottom-10 size-48 rounded-full bg-primary-content/10" />
            {getIconComponent('QrCode', 40)}
            <Typography variant="h5" className="mt-2 font-semibold">
              In a lecture?
            </Typography>
            <Typography variant="body2" className="opacity-90">
              Scan the QR on the projector and confirm with your fingerprint.
            </Typography>
            <LinkButton to="/scan" variant="neutral" size="lg" block className="mt-4" icon={getIconComponent('ScanLine', 20)}>
              Scan QR
            </LinkButton>
          </CardBody>
        </Card>

        <Card bordered className="shadow-sm">
          <CardBody className="gap-3">
            <CardTitle>{getIconComponent('TrendingUp', 20)} Overall attendance</CardTitle>
            {loadingSummary ? (
              <div className="skeleton h-32 w-full" />
            ) : totals.held === 0 ? (
              <Typography variant="body2" className="py-6 text-center text-base-content/60">
                Your attendance appears after your first lecture.
              </Typography>
            ) : (
              <>
                <div className="flex items-baseline gap-2">
                  <span className="text-5xl font-bold">{pct(Math.round(totals.rate * 10) / 10)}</span>
                  <span className="text-sm text-base-content/60">
                    {totals.present} of {totals.held} lectures
                  </span>
                </div>
                <ThresholdMeter value={totals.rate} okColor={c.present} lowColor={c.absent} />
                <SegmentedBar
                  label="Lecture outcomes"
                  parts={[
                    { label: 'Present', value: totals.present, color: c.present },
                    { label: 'Left early', value: totals.incomplete, color: c.incomplete },
                    { label: 'Absent', value: totals.absent, color: c.absent },
                  ]}
                />
              </>
            )}
          </CardBody>
        </Card>

        <Card bordered className="shadow-sm md:col-span-2 lg:col-span-1">
          <CardBody>
            <CardTitle>{getIconComponent('Radio', 20)} Live lectures</CardTitle>
            {!live ? (
              <div className="skeleton h-20 w-full" />
            ) : live.items.length === 0 ? (
              <Typography variant="body2" className="py-6 text-center text-base-content/60">
                No live lectures right now.
              </Typography>
            ) : (
              <ul className="divide-y divide-base-300">
                {live.items.map((s) => (
                  <li key={s.id} className="flex items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <Typography variant="body2" className="truncate font-semibold">
                        {s.course_code} · {s.course_name}
                      </Typography>
                      <Typography variant="caption" className="text-base-content/60">
                        Started {formatTime(s.started_at)}
                      </Typography>
                    </div>
                    <SessionStatusBadge status={s.status} />
                  </li>
                ))}
              </ul>
            )}
          </CardBody>
        </Card>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <ChartCard
          className="lg:col-span-2"
          title="Weekly attendance"
          subtitle="Share of each week's lectures you were present for (up to 12 weeks)"
          loading={loadingStats}
          empty={!weekly.some((w) => w.value != null)}
          emptyText="No lectures held in the last 12 weeks."
          table={{
            columns: ['Week', 'Held', 'Present', 'Left early', '%'],
            rows: weekly.map((w) => [w.label, w.week.held, w.week.present, w.week.incomplete, w.value == null ? '—' : pct(w.value)]),
          }}
        >
          <EChart option={weeklyOption} label="Weekly attendance percentage over the last 12 weeks" />
        </ChartCard>
        <ChartCard
          title="By course"
          subtitle="Present ÷ lectures held — open a course for every lecture"
          loading={loadingSummary}
          empty={heldCourses.length === 0}
          emptyText="No lectures held yet."
          table={{
            columns: ['Course', 'Held', 'Present', 'Left early', '%'],
            rows: heldCourses.map((s) => [s.course_code, s.lectures_held, s.confirmed, s.expired + s.temporary, pct(s.percentage)]),
          }}
        >
          <EChart
            option={courseOption}
            label="Attendance percentage per course"
            height={Math.max(160, heldCourses.length * 48 + 40)}
            onClick={(i) => heldCourses[i] && navigate(`/student/courses/${heldCourses[i].offering_id}`)}
          />
          <div className="flex flex-wrap gap-1">
            {courses.map((s) => (
              <LinkButton key={s.offering_id} to={`/student/courses/${s.offering_id}`} size="xs" variant="ghost" icon={getIconComponent('ChevronRight', 12)}>
                {s.course_code}
              </LinkButton>
            ))}
          </div>
        </ChartCard>
      </div>

      <section className="mt-8">
        <MyAttendanceTable
          title="Recent lectures"
          rows={recent?.items}
          loading={loadingRecent}
          headerActions={<LinkButton to="/student/history" variant="ghost" size="sm">View all</LinkButton>}
        />
      </section>
    </div>
  );
}
