import { useMemo, useState } from 'react';

import { academicApi, attendanceApi, sessionsApi } from '@/api';
import { StartLectureModal } from '@/components/academic';
import { PageHeader, SessionStatusBadge, SessionsTable, StatTile } from '@/components/attendance';
import { SlotHeatmap, StandingList, STREAK_ALERT } from '@/components/charts/Analytics';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { countColumns, dateLabel, outcomeColumns, rankedPercentBars } from '@/components/charts/options';
import { ATTENDANCE_THRESHOLD, pct, useChartColors } from '@/components/charts/theme';
import { Typography } from '@/components/Typography';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { Select } from '@/components/ui/Select';
import { term, termLc } from '@/config/institution';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import { formatTime, getIconComponent } from '@/utils';

export default function ProfessorDashboard() {
  const user = useAuthStore((s) => s.user);
  const [starting, setStarting] = useState(false);
  const { data: courses, loading: loadingCourses } = useApiQuery('offerings:mine-active', () => academicApi.offerings({ active: true, size: 100 }), {
    tags: ['offerings'],
  });
  const { data: open } = useApiQuery('sessions:open', () => sessionsApi.list({ status: ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION'], size: 10 }), {
    tags: ['sessions'],
    pollMs: 30_000,
  });
  const { data: recent, loading: loadingRecent } = useApiQuery('sessions:recent', () => sessionsApi.list({ size: 5 }), { tags: ['sessions'] });
  const { data: closed } = useApiQuery('sessions:closed-count', () => sessionsApi.list({ status: ['CLOSED'], size: 1 }), { tags: ['sessions'] });
  const { data: overview, loading: loadingOverview } = useApiQuery('stats:overview:90', () => attendanceApi.overview(90), {
    tags: ['sessions', 'attendance'],
  });
  const c = useChartColors();
  const [picked, setPicked] = useState('');
  const courseId = picked || overview?.courses[0]?.offering_id || '';
  const { data: course, loading: loadingCourse } = useApiQuery(
    `stats:offering:${courseId}`,
    () => attendanceApi.offeringStats(courseId),
    { tags: ['sessions', 'attendance'], enabled: Boolean(courseId) },
  );

  const courseRates = useMemo(
    () =>
      (overview?.courses ?? []).map((r) => ({
        label: r.course_code,
        value: r.rate,
        detail: `${r.held} lectures × ${r.enrolled} ${termLc('students')}`,
      })),
    [overview],
  );
  const lectureRows = useMemo(
    () =>
      (course?.lectures ?? []).slice(-12).map((l) => ({
        label: dateLabel(l.started_at.slice(0, 10)),
        present: l.present,
        incomplete: l.incomplete,
        absent: l.absent,
      })),
    [course],
  );
  const checkins = useMemo(
    () => (overview?.checkin_minutes ?? []).map((b) => ({ label: b.label, value: b.count, detail: `${b.label} min after start` })),
    [overview],
  );
  const rateOption = useMemo(() => rankedPercentBars(c, courseRates, 'Attendance by course'), [c, courseRates]);
  const lectureOption = useMemo(() => outcomeColumns(c, lectureRows), [c, lectureRows]);
  const checkinOption = useMemo(() => countColumns(c, checkins, 'Check-ins', 'check-ins'), [c, checkins]);

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title={`Good to see you, ${user?.name.split(' ')[0] ?? term('professor')}`}
        description={`Start a lecture and let ${termLc('students')} scan in.`}
        actions={
          <Button icon={getIconComponent('Play', 18)} onClick={() => setStarting(true)} disabled={!courses?.items.length}>
            Start lecture
          </Button>
        }
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile title="My courses" value={courses?.total ?? 0} icon="GraduationCap" loading={loadingCourses} />
        <StatTile title="Open lectures" value={open?.total ?? 0} icon="Radio" tone="success" />
        <StatTile title="Lectures held" value={closed?.total ?? 0} icon="Presentation" tone="info" />
        <StatTile
          title="Average attendance"
          value={overview?.lectures_held ? pct(overview.rate) : '—'}
          icon="TrendingUp"
          tone={!overview?.lectures_held || overview.rate >= ATTENDANCE_THRESHOLD ? 'primary' : 'error'}
          description={`Last 90 days${overview?.lectures_held && overview.rate < ATTENDANCE_THRESHOLD ? ` · below ${ATTENDANCE_THRESHOLD}%` : ''}`}
          loading={loadingOverview}
        />
      </div>

      {open?.items.length ? (
        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
          {open.items.map((s) => (
            <Card key={s.id} bordered className="border-primary/40 shadow-md">
              <CardBody>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Typography variant="h5" className="font-semibold">
                      {s.course_code}
                    </Typography>
                    <Typography variant="body2" className="text-base-content/70">
                      {s.course_name} · {s.open_to_all ? 'Open to all' : 'Enrolled only'}
                    </Typography>
                  </div>
                  <SessionStatusBadge status={s.status} />
                </div>
                <Typography variant="caption" className="text-base-content/70">
                  {s.started_at ? `Started ${formatTime(s.started_at)}` : 'Not started yet'}
                </Typography>
                <div className="card-actions mt-2">
                  <LinkButton to={`/professor/sessions/${s.id}/live`} icon={getIconComponent('Radio', 16)}>
                    Open live screen
                  </LinkButton>
                  <LinkButton to={`/professor/sessions/${s.id}`} variant="ghost">
                    Details
                  </LinkButton>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      ) : null}

      {courses && courses.items.length === 0 && (
        <Typography variant="body2" className="mt-6 text-base-content/70">
          No courses are assigned to you yet. The administrator maps professors to courses each semester.
        </Typography>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-2"
          title="Attendance by course"
          subtitle="Present ÷ (lectures × enrolled), last 90 days"
          loading={loadingOverview}
          empty={!courseRates.length}
          emptyText="No lectures held in the last 90 days."
          table={{
            columns: ['Course', 'Lectures', 'Enrolled', 'Attendance'],
            rows: (overview?.courses ?? []).map((r) => [r.course_code, r.held, r.enrolled, pct(r.rate)]),
          }}
        >
          <EChart option={rateOption} label="Attendance rate per course" height={Math.max(180, courseRates.length * 44 + 40)} />
        </ChartCard>
        <ChartCard
          className="lg:col-span-3"
          title="Lecture by lecture"
          subtitle={course ? `${course.course_code} · ${course.course_name} — last ${lectureRows.length} lectures` : 'Pick a course'}
          legend={[
            { label: 'Present', color: c.present },
            { label: 'Left early', color: c.incomplete },
            { label: 'Absent', color: c.absent },
          ]}
          loading={loadingOverview || (Boolean(courseId) && loadingCourse && !course)}
          empty={!lectureRows.length}
          emptyText="No lectures held for this course yet."
          actions={
            overview?.courses.length ? (
              <div className="w-36">
                <Select
                  size="xs"
                  value={courseId}
                  onChange={(v) => setPicked(String(v))}
                  options={overview.courses.map((r) => ({ value: r.offering_id, label: r.course_code }))}
                />
              </div>
            ) : null
          }
          table={{
            columns: ['Lecture', 'Present', 'Left early', 'Absent'],
            rows: lectureRows.map((r) => [r.label, r.present, r.incomplete, r.absent]),
          }}
        >
          <EChart option={lectureOption} label={`Present, incomplete and absent ${termLc('students')} per lecture`} />
        </ChartCard>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-3"
          title={`${term('students')} below ${ATTENDANCE_THRESHOLD}%`}
          subtitle="Across your courses, last 90 days (at least 3 lectures held)"
          loading={loadingOverview}
          empty={!overview?.at_risk.length}
          emptyText={`Everyone is at or above ${ATTENDANCE_THRESHOLD}%.`}
        >
          <StandingList rows={overview?.at_risk ?? []} hrefFor={(r) => `/professor/students/${r.student.id}`} />
        </ChartCard>
        <ChartCard
          className="lg:col-span-2"
          title={`When ${termLc('students')} check in`}
          subtitle="Minutes after the lecture started"
          loading={loadingOverview}
          empty={!checkins.some((b) => b.value)}
          emptyText="No check-ins yet."
          table={{ columns: ['Minutes', 'Check-ins'], rows: checkins.map((b) => [b.label, b.value]) }}
        >
          <EChart option={checkinOption} label="Number of check-ins by minutes after the lecture started" />
        </ChartCard>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-2"
          title="Missing lectures in a row"
          subtitle={`${term('students')} who missed the last ${STREAK_ALERT}+ lectures of a course — reach out early`}
          loading={loadingOverview}
          empty={!overview?.streaks.length}
          emptyText="No one is on a run of missed lectures."
        >
          <StandingList rows={overview?.streaks ?? []} hrefFor={(r) => `/professor/students/${r.student.id}`} />
        </ChartCard>
        <ChartCard
          className="lg:col-span-3"
          title="Attendance by day and time"
          subtitle={`Enrolled ${termLc('students')} present, by the slot the lecture started in (last 90 days)`}
          loading={loadingOverview}
          empty={!overview?.slots.length}
          emptyText="No lectures in the last 90 days."
          table={{
            columns: ['Day', 'Starts', 'Lectures', 'Attendance'],
            rows: (overview?.slots ?? []).map((s) => [['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][s.weekday], `${s.hour}:00`, s.lectures, pct(s.rate)]),
          }}
        >
          <SlotHeatmap slots={overview?.slots ?? []} />
        </ChartCard>
      </div>

      <section className="mt-8">
        <SessionsTable
          title="Recent lectures"
          rows={recent?.items}
          loading={loadingRecent}
          basePath="/professor/sessions"
          headerActions={<LinkButton to="/professor/sessions" variant="ghost" size="sm">All lectures</LinkButton>}
        />
      </section>
      <StartLectureModal isOpen={starting} onClose={() => setStarting(false)} />
    </div>
  );
}
