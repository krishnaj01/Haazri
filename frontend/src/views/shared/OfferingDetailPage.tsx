import { useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { academicApi, attendanceApi, sessionsApi } from '@/api';
import { EnrollStudentsModal, OfferingProfessorsModal, OfferingThresholdModal, StartLectureModal } from '@/components/academic';
import { PageHeader, pageProps, ReasonModal, RowActions, SessionsTable, StatTile, UserCell } from '@/components/attendance';
import { SlotHeatmap, StandingList, STREAK_ALERT } from '@/components/charts/Analytics';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { countColumns, dateLabel, outcomeColumns, percentTrend } from '@/components/charts/options';
import { pct, useChartColors } from '@/components/charts/theme';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { programLabel, term, termLc } from '@/config/institution';
import { appConfig } from '@/config/runtime';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore, useToastStore } from '@/store';
import type { Enrollment } from '@/types';

const SOURCE_LABEL: Record<string, string> = { CSV: 'CSV import', API: 'API', MANUAL: 'Added by admin' };
import { formatDate, getIconComponent, toAppError } from '@/utils';

/** One course offering. Admins manage professors and enrollments; professors see the roster. */
export default function OfferingDetailPage() {
  const { offeringId = '' } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToastStore();
  const isAdmin = useAuthStore((s) => s.user?.role === 'ADMIN');
  const base = isAdmin ? '/admin' : '/professor';
  const [page, setPage] = useState(1);
  const [editProfs, setEditProfs] = useState(false);
  const [editThreshold, setEditThreshold] = useState(false);
  const [enrolling, setEnrolling] = useState(false);
  const [starting, setStarting] = useState(false);
  const [removing, setRemoving] = useState<Enrollment | null>(null);
  const [deleting, setDeleting] = useState(false);

  const { data: offering, loading, error } = useApiQuery(`offering:${offeringId}`, () => academicApi.offering(offeringId), {
    tags: ['offerings'],
  });
  const { data: roster, loading: rosterLoading } = useApiQuery(
    `offering:${offeringId}:roster:${page}`,
    () => academicApi.enrollments(offeringId, { page, size: 25 }),
    { tags: ['enrollments'] },
  );
  const { data: lectures, loading: lecturesLoading } = useApiQuery(
    `offering:${offeringId}:lectures`,
    () => sessionsApi.list({ offering_id: offeringId, size: 10 }),
    { tags: ['sessions'] },
  );
  const { data: stats, loading: statsLoading } = useApiQuery(`stats:offering:${offeringId}`, () => attendanceApi.offeringStats(offeringId), {
    tags: ['sessions', 'attendance', 'enrollments'],
  });
  const c = useChartColors();
  const lectureRates = useMemo(
    () =>
      (stats?.lectures ?? []).map((l) => ({
        label: dateLabel(l.started_at.slice(0, 10)),
        value: l.rate,
        detail: `${l.present} present, ${l.incomplete} left early, ${l.absent} absent`,
        raw: l,
      })),
    [stats],
  );
  const checkins = useMemo(
    () => (stats?.checkin_minutes ?? []).map((b) => ({ label: b.label, value: b.count, detail: `${b.label} min after start` })),
    [stats],
  );
  const trendOption = useMemo(() => percentTrend(c, lectureRates, 'Attendance per lecture', stats?.threshold), [c, lectureRates, stats?.threshold]);
  const outcomeOption = useMemo(
    () => outcomeColumns(c, lectureRates.map((r) => ({ label: r.label, present: r.raw.present, incomplete: r.raw.incomplete, absent: r.raw.absent }))),
    [c, lectureRates],
  );
  const checkinOption = useMemo(() => countColumns(c, checkins, 'Check-ins', 'check-ins'), [c, checkins]);
  const [update] = useApiMutation(academicApi.updateOffering, ['offerings']);
  const [unenroll, unenrolling] = useApiMutation(academicApi.unenroll, ['enrollments', 'offerings']);
  const [remove, deletingBusy] = useApiMutation(academicApi.deleteOffering, ['offerings']);

  if (error) {
    return (
      <div className="p-6">
        <Typography variant="body2" className="text-base-content/70">This course offering was not found.</Typography>
      </div>
    );
  }
  if (loading || !offering) return <div className="skeleton m-6 h-64" />;

  const toggleActive = async () => {
    try {
      await update(offering.id, { is_active: !offering.is_active });
      addToast({ message: offering.is_active ? 'Offering deactivated' : 'Offering activated', variant: 'success' });
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  const columns: ColumnConfig<Enrollment>[] = [
    { key: 'name', header: term('student'), customRender: (_v, e) => <UserCell name={e.name} email={e.email} avatarUrl={e.avatar_url} /> },
    { key: 'roll_no', header: term('roll_no'), customRender: (_v, e) => <span className="font-mono text-xs">{e.profile?.roll_no ?? '—'}</span> },
    {
      key: 'program',
      header: 'Program',
      className: 'hidden md:table-cell',
      customRender: (_v, e) => (e.profile?.program ? `${e.profile.department?.code ?? '—'} · ${programLabel(e.profile.program)} · ${e.profile.batch_year ?? ''}` : '—'),
    },
    { key: 'source', header: 'Added', className: 'hidden md:table-cell', customRender: (_v, e) => `${SOURCE_LABEL[e.source] ?? e.source} · ${formatDate(e.enrolled_at)}` },
    ...(isAdmin
      ? [
          {
            key: 'actions',
            header: '',
            align: 'right' as const,
            customRender: (_v: unknown, e: Enrollment) => (
              <RowActions actions={[{ label: 'Remove from course', icon: 'Trash', danger: true, onClick: () => setRemoving(e) }]} />
            ),
          },
        ]
      : []),
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title={`${offering.course.code} · ${offering.course.name}`}
        description={`${offering.semester.name}${offering.course.department ? ` · ${offering.course.department.name}` : ''}`}
        actions={
          isAdmin ? (
            <>
              <Button variant="ghost" icon={getIconComponent('Power', 16)} onClick={() => void toggleActive()}>
                {offering.is_active ? 'Deactivate' : 'Activate'}
              </Button>
              <Button variant="ghost" className="text-error" icon={getIconComponent('Trash', 16)} onClick={() => setDeleting(true)}>
                Delete
              </Button>
              <Button icon={getIconComponent('UserPlus', 16)} onClick={() => setEnrolling(true)}>
                Enroll {termLc('students')}
              </Button>
            </>
          ) : (
            <Button icon={getIconComponent('Play', 16)} disabled={!offering.is_active} onClick={() => setStarting(true)}>
              Start lecture
            </Button>
          )
        }
      />

      <div className="mb-6 grid grid-cols-1 gap-4 md:grid-cols-3">
        <Card bordered className="shadow-sm md:col-span-2">
          <CardBody>
            <div className="flex items-center justify-between">
              <CardTitle>{getIconComponent('GraduationCap', 18)} {term('professors')}</CardTitle>
              {isAdmin && (
                <Button size="sm" variant="ghost" icon={getIconComponent('Pencil', 14)} onClick={() => setEditProfs(true)}>
                  Change
                </Button>
              )}
            </div>
            <div className="flex flex-col gap-2">
              {offering.professors.map((p) => (
                <div key={p.id} className="flex items-center justify-between">
                  <UserCell name={p.name} email={p.email} avatarUrl={p.avatar_url} />
                  {p.is_primary && <Badge size="sm" variant="primary" outline>Primary</Badge>}
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
        <Card bordered className="shadow-sm">
          <CardBody>
            <CardTitle>{getIconComponent('Users', 18)} Enrollment</CardTitle>
            <Typography variant="h3" className="font-bold">{offering.enrolled_count}</Typography>
            <Typography variant="caption" className="text-base-content/70">
              Only enrolled {termLc('students')} can mark attendance, unless a lecture is opened to everyone.
            </Typography>
            <div className="mt-2 flex items-center justify-between gap-2 text-sm">
              <span className="text-base-content/70">
                Required attendance:{' '}
                <strong className="text-base-content">{offering.attendance_threshold ?? appConfig.attendance_threshold}%</strong>
                {offering.attendance_threshold == null && ' (institute default)'}
              </span>
              {isAdmin && (
                <Button size="sm" variant="ghost" icon={getIconComponent('Pencil', 14)} onClick={() => setEditThreshold(true)}>
                  Change
                </Button>
              )}
            </div>
            {!offering.is_active && <Badge variant="neutral" outline>Inactive</Badge>}
          </CardBody>
        </Card>
      </div>

      <section className="mb-8">
        <Typography variant="h4" className="mb-4 font-semibold" component="h2">
          Analytics
        </Typography>
        {statsLoading && !stats ? (
          <div className="skeleton h-64 w-full" />
        ) : stats && stats.held === 0 ? (
          <Typography variant="body2" className="text-base-content/70">
            Analytics appear once the first lecture of this course has been held.
          </Typography>
        ) : stats ? (
          <div className="flex flex-col gap-6">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile
                title="Attendance"
                value={pct(stats.rate)}
                icon="TrendingUp"
                tone={stats.rate >= stats.threshold ? 'primary' : 'error'}
                description={`${stats.held} lectures × ${stats.enrolled} ${termLc('students')}${stats.rate < stats.threshold ? ` · below ${stats.threshold}%` : ''}`}
              />
              <StatTile
                title="Left early"
                value={stats.lectures.reduce((n, l) => n + l.incomplete, 0)}
                icon="LogOut"
                tone="warning"
                description="Checked in but never confirmed"
              />
              <StatTile
                title={`Below ${stats.threshold}%`}
                value={stats.students.filter((s) => s.held >= appConfig.at_risk_min_lectures && s.percentage < stats.threshold).length}
                icon="AlertTriangle"
                tone="error"
                description={`of ${stats.students.length} students`}
              />
              <StatTile
                title={`Missed ${STREAK_ALERT}+ in a row`}
                value={stats.students.filter((s) => s.current_streak >= STREAK_ALERT).length}
                icon="History"
                tone="error"
                description="Currently on a run of absences"
              />
            </div>
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
              <ChartCard
                className="lg:col-span-3"
                title="Attendance per lecture"
                subtitle={`Enrolled ${termLc('students')} present at each lecture`}
                table={{ columns: ['Lecture', 'Present', 'Left early', 'Absent', '%'], rows: lectureRates.map((r) => [r.label, r.raw.present, r.raw.incomplete, r.raw.absent, pct(r.value)]) }}
              >
                <EChart option={trendOption} label="Attendance percentage per lecture" />
              </ChartCard>
              <ChartCard
                className="lg:col-span-2"
                title="By day and time"
                subtitle="Attendance by the slot the lecture started in"
                table={{
                  columns: ['Day', 'Starts', 'Lectures', 'Attendance'],
                  rows: stats.slots.map((s) => [['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][s.weekday], `${s.hour}:00`, s.lectures, pct(s.rate)]),
                }}
              >
                <SlotHeatmap slots={stats.slots} />
              </ChartCard>
            </div>
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
              <ChartCard
                className="lg:col-span-3"
                title="Lecture by lecture"
                subtitle="Present, left early (no final scan) and absent"
                legend={[
                  { label: 'Present', color: c.present },
                  { label: 'Left early', color: c.incomplete },
                  { label: 'Absent', color: c.absent },
                ]}
                table={{ columns: ['Lecture', 'Present', 'Left early', 'Absent'], rows: lectureRates.map((r) => [r.label, r.raw.present, r.raw.incomplete, r.raw.absent]) }}
              >
                <EChart option={outcomeOption} label="Present, left early and absent per lecture" />
              </ChartCard>
              <ChartCard
                className="lg:col-span-2"
                title={`When ${termLc('students')} check in`}
                subtitle="Minutes after the lecture started"
                table={{ columns: ['Minutes', 'Check-ins'], rows: checkins.map((b) => [b.label, b.value]) }}
              >
                <EChart option={checkinOption} label="Check-ins by minutes after the lecture started" />
              </ChartCard>
            </div>
            <ChartCard title={term('students')} subtitle={`Lowest attendance first — open a ${termLc('student')} for every lecture`} empty={!stats.students.length} emptyText="Nobody enrolled yet.">
              <StandingList rows={stats.students} showCourse={false} hrefFor={(r) => `${base}/students/${r.student.id}`} />
            </ChartCard>
          </div>
        ) : null}
      </section>

      <InfinityTable
        onRowClick={(e) => navigate(`${base}/students/${e.student_id}`)}
        title={`Enrolled ${termLc('students')}`}
        data={(roster?.items ?? []) as Enrollment[] & Record<string, unknown>[]}
        columns={columns}
        loading={rosterLoading}
        pagination={pageProps(roster, setPage)}
        emptyTitle="Nobody enrolled yet"
        emptyDescription={isAdmin ? `Enroll ${termLc('students')} here or upload enrollments as a CSV under Imports.` : `Ask the admin to enroll your ${termLc('students')}.`}
      />

      <div className="mt-6">
        <SessionsTable
          title="Recent lectures"
          rows={lectures?.items}
          loading={lecturesLoading}
          basePath={`${base}/sessions`}
        />
      </div>

      {isAdmin && (
        <>
          <OfferingProfessorsModal isOpen={editProfs} onClose={() => setEditProfs(false)} offering={offering} />
          <OfferingThresholdModal isOpen={editThreshold} onClose={() => setEditThreshold(false)} offering={offering} />
        </>
      )}
      {isAdmin && enrolling && <EnrollStudentsModal offering={offering} onClose={() => setEnrolling(false)} />}
      {!isAdmin && <StartLectureModal isOpen={starting} onClose={() => setStarting(false)} defaultOfferingId={offering.id} />}
      <ReasonModal
        isOpen={Boolean(removing)}
        onClose={() => setRemoving(null)}
        loading={unenrolling}
        title={`Remove ${removing?.name}?`}
        message="Their past attendance stays on record."
        confirmText="Remove"
        variant="error"
        onConfirm={async () => {
          if (!removing) return;
          try {
            await unenroll(offering.id, removing.student_id);
            addToast({ message: `${removing.name} removed`, variant: 'success' });
            setRemoving(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
      <ReasonModal
        isOpen={deleting}
        onClose={() => setDeleting(false)}
        loading={deletingBusy}
        title={`Delete ${offering.course.code} in ${offering.semester.name}?`}
        message="Only possible if no lecture was held. Otherwise deactivate it."
        confirmText="Delete"
        variant="error"
        onConfirm={async () => {
          try {
            await remove(offering.id);
            addToast({ message: 'Offering deleted', variant: 'success' });
            navigate('/admin/offerings');
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </div>
  );
}
