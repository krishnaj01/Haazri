import { useMemo } from 'react';

import { academicApi, adminApi, attendanceApi, sessionsApi } from '@/api';
import { PageHeader, SessionsTable, StatTile } from '@/components/attendance';
import { SlotHeatmap, StandingList, STREAK_ALERT } from '@/components/charts/Analytics';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { countColumns, dateLabel, percentTrend, rankedCountBars, rankedPercentBars } from '@/components/charts/options';
import { ATTENDANCE_THRESHOLD, pct, useChartColors } from '@/components/charts/theme';
import { Alert } from '@/components/ui/Alert';
import { LinkButton } from '@/components/ui/Button';
import { term, termLc } from '@/config/institution';
import { useApiQuery } from '@/hooks/useApiQuery';
import { getIconComponent } from '@/utils';

/** Plain-language names for SCAN_REJECTED error codes. */
const REJECTION: Record<string, string> = {
  qr_expired_at_scan: 'QR had expired',
  scan_too_old: 'Sent too late after scanning',
  scan_time_in_future: 'Device clock ahead',
  scan_outside_session_window: 'Outside the lecture window',
  no_temporary_record: 'Final scan without check-in',
  not_enrolled: 'Not enrolled',
  qr_invalid_signature: 'Invalid / forged QR',
  qr_malformed: 'Unreadable QR',
  session_finalized: 'Lecture already finalised',
  session_not_found: 'Unknown lecture',
  webauthn_invalid: 'Biometric check failed',
  clone_suspected: 'Cloned passkey suspected',
  no_active_device: 'No registered device',
  unknown: 'Other',
};

export default function AdminDashboard() {
  const c = useChartColors();
  const { data: stats, loading } = useApiQuery('admin:stats', adminApi.stats, { tags: ['stats'], pollMs: 60_000 });
  const { data: offerings } = useApiQuery('offerings:current-count', () => academicApi.offerings({ current: true, size: 1 }), {
    tags: ['offerings'],
  });
  const { data: live, loading: loadingLive } = useApiQuery('sessions:live-admin', () => sessionsApi.live({ size: 10 }), {
    tags: ['sessions'],
    pollMs: 30_000,
  });
  const { data: overview, loading: loadingOverview } = useApiQuery('stats:overview:90', () => attendanceApi.overview(90), {
    tags: ['sessions', 'attendance'],
  });
  const { data: audit, loading: loadingAudit } = useApiQuery('audit:summary:30', () => adminApi.auditSummary(30), { tags: ['audit'] });
  const role = stats?.users_by_role ?? {};

  const daily = useMemo(
    () =>
      (overview?.daily ?? []).slice(-30).map((d) => ({
        label: dateLabel(d.date),
        value: d.lectures,
        detail: `${dateLabel(d.date)} · ${d.present} ${termLc('students')} present`,
      })),
    [overview],
  );
  const weekly = useMemo(
    () => (overview?.weekly ?? []).map((w) => ({ label: dateLabel(w.week_start), value: w.rate, detail: `of enrolled ${termLc('students')} present` })),
    [overview],
  );
  const courseRates = useMemo(
    () => (overview?.courses ?? []).map((r) => ({ label: r.course_code, value: r.rate, detail: `${r.held} lectures × ${r.enrolled} ${termLc('students')}` })),
    [overview],
  );
  const rejections = useMemo(
    () => (audit?.scan_rejections ?? []).map((r) => ({ label: REJECTION[r.key] ?? r.key, value: r.count })),
    [audit],
  );
  const checkins = useMemo(
    () => (overview?.checkin_minutes ?? []).map((b) => ({ label: b.label, value: b.count, detail: `${b.label} min after start` })),
    [overview],
  );
  const rejectedTotal = rejections.reduce((n, r) => n + r.value, 0);

  const dailyOption = useMemo(() => countColumns(c, daily, 'Lectures', 'lectures'), [c, daily]);
  const weeklyOption = useMemo(() => percentTrend(c, weekly, 'Institute attendance'), [c, weekly]);
  const courseOption = useMemo(() => rankedPercentBars(c, courseRates, 'Attendance by course'), [c, courseRates]);
  const rejectionOption = useMemo(() => rankedCountBars(c, rejections, 'Rejected scans'), [c, rejections]);
  const checkinOption = useMemo(() => countColumns(c, checkins, 'Check-ins', 'check-ins'), [c, checkins]);

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="Overview" description="Institute-wide attendance administration." />
      {stats && stats.pending_professors > 0 && (
        <Alert variant="warning" icon={getIconComponent('UserPlus', 20)} className="mb-6">
          <span className="flex flex-wrap items-center justify-between gap-3">
            {stats.pending_professors} professor account{stats.pending_professors === 1 ? '' : 's'} awaiting approval.
            <LinkButton to="/admin/approvals" size="sm">Review</LinkButton>
          </span>
        </Alert>
      )}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatTile
          title={term('students')}
          value={role.STUDENT ?? 0}
          icon="Users"
          loading={loading}
          description={stats?.suspended_users ? `${stats.suspended_users} suspended account${stats.suspended_users === 1 ? '' : 's'}` : undefined}
        />
        <StatTile title={term('professors')} value={role.PROFESSOR ?? 0} icon="GraduationCap" tone="info" loading={loading} />
        <StatTile title={`Courses this ${termLc('semester')}`} value={offerings?.total ?? 0} icon="BookOpen" tone="accent" />
        <StatTile title="Live lectures" value={live?.total ?? 0} icon="Radio" tone="success" />
        <StatTile title="Device requests" value={stats?.pending_device_requests ?? 0} icon="Smartphone" tone="warning" description="Pending, across all reviewers" loading={loading} />
        <StatTile
          title="Attendance"
          value={overview?.lectures_held ? pct(overview.rate) : '—'}
          icon="TrendingUp"
          tone={!overview?.lectures_held || overview.rate >= ATTENDANCE_THRESHOLD ? 'primary' : 'error'}
          description={overview ? `${overview.lectures_held} lectures, last 90 days${overview.lectures_held && overview.rate < ATTENDANCE_THRESHOLD ? ` · below ${ATTENDANCE_THRESHOLD}%` : ''}` : undefined}
          loading={loadingOverview}
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-3"
          title="Lectures per day"
          subtitle="Closed lectures, last 30 days"
          loading={loadingOverview}
          empty={!daily.some((d) => d.value)}
          emptyText="No lectures in the last 30 days."
          table={{ columns: ['Day', 'Lectures'], rows: daily.map((d) => [d.label, d.value]) }}
        >
          <EChart option={dailyOption} label="Number of lectures held per day over the last 30 days" />
        </ChartCard>
        <ChartCard
          className="lg:col-span-2"
          title="Weekly attendance rate"
          subtitle={`Enrolled ${termLc('students')} present, all courses`}
          loading={loadingOverview}
          empty={!weekly.length}
          emptyText="No lectures in the last 90 days."
          table={{ columns: ['Week of', 'Attendance'], rows: weekly.map((w) => [w.label, pct(w.value)]) }}
        >
          <EChart option={weeklyOption} label="Institute-wide weekly attendance rate" />
        </ChartCard>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-2"
          title="Attendance by course"
          subtitle="Last 90 days"
          loading={loadingOverview}
          empty={!courseRates.length}
          emptyText="No lectures in the last 90 days."
          table={{
            columns: ['Course', 'Lectures', 'Enrolled', 'Attendance'],
            rows: (overview?.courses ?? []).map((r) => [r.course_code, r.held, r.enrolled, pct(r.rate)]),
          }}
        >
          <EChart option={courseOption} label="Attendance rate per course" height={Math.max(180, courseRates.length * 40 + 40)} />
        </ChartCard>
        <ChartCard
          className="lg:col-span-3"
          title="Rejected scans"
          subtitle={`Why scans were refused, last 30 days${rejectedTotal ? ` · ${rejectedTotal} in total` : ''}`}
          loading={loadingAudit}
          empty={!rejections.length}
          emptyText="No rejected scans in the last 30 days."
          actions={<LinkButton to="/admin/audit" variant="ghost" size="xs">Audit log</LinkButton>}
          table={{ columns: ['Reason', 'Scans'], rows: rejections.map((r) => [r.label, r.value]) }}
        >
          <EChart option={rejectionOption} label="Rejected scans by reason" height={Math.max(180, rejections.length * 40 + 24)} />
        </ChartCard>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <ChartCard
          className="lg:col-span-3"
          title={`${term('students')} below ${ATTENDANCE_THRESHOLD}%`}
          subtitle="Per course, last 90 days (at least 3 lectures held)"
          loading={loadingOverview}
          empty={!overview?.at_risk.length}
          emptyText={`Every ${termLc('student')} is at or above their course's required %.`}
        >
          <StandingList rows={overview?.at_risk ?? []} hrefFor={(r) => `/admin/students/${r.student.id}`} />
        </ChartCard>
        <ChartCard
          className="lg:col-span-2"
          title={`When ${termLc('students')} check in`}
          subtitle="Minutes after the lecture started, last 90 days"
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
          <StandingList rows={overview?.streaks ?? []} hrefFor={(r) => `/admin/students/${r.student.id}`} />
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
          title="Live right now"
          rows={live?.items}
          loading={loadingLive}
          basePath="/admin/sessions"
          emptyTitle="Nothing live right now"
          emptyDescription="Lectures appear here while they are running."
          headerActions={<LinkButton to="/admin/sessions" variant="ghost" size="sm">All lectures</LinkButton>}
        />
      </section>
    </div>
  );
}
