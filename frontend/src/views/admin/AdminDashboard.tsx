import { academicApi, adminApi, sessionsApi } from '@/api';
import { PageHeader, SessionsTable, StatTile } from '@/components/attendance';
import { Alert } from '@/components/ui/Alert';
import { LinkButton } from '@/components/ui/Button';
import { useApiQuery } from '@/hooks/useApiQuery';
import { getIconComponent } from '@/utils';

export default function AdminDashboard() {
  const { data: stats, loading } = useApiQuery('admin:stats', adminApi.stats, { tags: ['stats'], pollMs: 60_000 });
  const { data: offerings } = useApiQuery('offerings:current-count', () => academicApi.offerings({ current: true, size: 1 }), {
    tags: ['offerings'],
  });
  const { data: live, loading: loadingLive } = useApiQuery('sessions:live-admin', () => sessionsApi.live({ size: 10 }), {
    tags: ['sessions'],
    pollMs: 30_000,
  });
  const role = stats?.users_by_role ?? {};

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
        <StatTile title="Students" value={role.STUDENT ?? 0} icon="Users" loading={loading} />
        <StatTile title="Professors" value={role.PROFESSOR ?? 0} icon="GraduationCap" tone="info" loading={loading} />
        <StatTile title="Courses this semester" value={offerings?.total ?? 0} icon="BookOpen" tone="accent" />
        <StatTile title="Live lectures" value={live?.total ?? 0} icon="Radio" tone="success" />
        <StatTile title="Device requests" value={stats?.pending_device_requests ?? 0} icon="Smartphone" tone="warning" description="Pending, across all reviewers" loading={loading} />
        <StatTile title="Suspended" value={stats?.suspended_users ?? 0} icon="Ban" tone="error" loading={loading} />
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
