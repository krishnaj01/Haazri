import {
  HiOutlineAcademicCap,
  HiOutlineArrowRight,
  HiOutlineDevicePhoneMobile,
  HiOutlineNoSymbol,
  HiOutlineSignal,
  HiOutlineUserGroup,
  HiOutlineUserPlus,
} from 'react-icons/hi2';

import { SessionsTable } from '@/components/domain/SessionsTable';
import { PageHeader } from '@/components/layout/PageHeader';
import { Callout, Card, CardHeader, LinkButton, StatCard } from '@/components/ui';
import { useAdminStatsQuery } from '@/services/api/endpoints/admin';
import { useCoursesQuery } from '@/services/api/endpoints/courses';
import { useLiveSessionsQuery } from '@/services/api/endpoints/sessions';

export default function AdminDashboard() {
  const { data: stats, isLoading } = useAdminStatsQuery(undefined, { pollingInterval: 60_000 });
  const { data: courses } = useCoursesQuery({ size: 1 });
  const { data: live, isLoading: loadingLive } = useLiveSessionsQuery({ size: 10 }, { pollingInterval: 30_000 });
  const role = stats?.users_by_role ?? {};

  return (
    <>
      <PageHeader title="Overview" description="Institute-wide attendance administration." />

      {stats && stats.pending_professors > 0 && (
        <Callout
          tone="warning"
          icon={HiOutlineUserPlus}
          title={`${stats.pending_professors} professor account${stats.pending_professors === 1 ? '' : 's'} awaiting approval`}
          action={<LinkButton to="/admin/approvals" size="sm">Review</LinkButton>}
          className="mb-6"
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard label="Students" value={role.STUDENT ?? 0} icon={HiOutlineUserGroup} loading={isLoading} />
        <StatCard label="Professors" value={role.PROFESSOR ?? 0} icon={HiOutlineAcademicCap} tone="info" loading={isLoading} />
        <StatCard label="Courses" value={courses?.total ?? 0} icon={HiOutlineAcademicCap} tone="neutral" />
        <StatCard label="Live lectures" value={live?.total ?? 0} icon={HiOutlineSignal} tone="success" />
        <StatCard label="Device requests" value={stats?.pending_device_requests ?? 0} icon={HiOutlineDevicePhoneMobile} tone="warning" loading={isLoading} hint="Pending, across all reviewers" />
        <StatCard label="Suspended" value={stats?.suspended_users ?? 0} icon={HiOutlineNoSymbol} tone="danger" loading={isLoading} />
      </div>

      <Card padding="none" className="mt-8">
        <div className="p-5 pb-0 sm:p-6 sm:pb-0">
          <CardHeader
            title="Live right now"
            actions={<LinkButton to="/admin/sessions" variant="ghost" size="sm" trailingIcon={HiOutlineArrowRight}>All lectures</LinkButton>}
          />
        </div>
        <SessionsTable rows={live?.items} loading={loadingLive} basePath="/admin/sessions" />
      </Card>
    </>
  );
}
