import { HiOutlineArrowRight, HiOutlineChartBar, HiOutlineDevicePhoneMobile, HiOutlineQrCode, HiOutlineSignal } from 'react-icons/hi2';

import { MyAttendanceTable } from '@/components/domain/AttendanceTables';
import { AttendanceSummaryCard } from '@/components/domain/AttendanceSummaryCard';
import { SessionStatusBadge } from '@/components/domain/StatusBadges';
import { PageHeader } from '@/components/layout/PageHeader';
import { Callout, Card, CardHeader, EmptyState, LinkButton, Skeleton, Text } from '@/components/ui';
import { POLL } from '@/config/constants';
import { useAuth } from '@/features/auth/useAuth';
import { useMyAttendanceQuery, useMySummaryQuery } from '@/services/api/endpoints/attendance';
import { useLiveSessionsQuery } from '@/services/api/endpoints/sessions';
import { formatTime } from '@/utils/format';

export default function StudentDashboard() {
  const { user } = useAuth();
  const { data: live } = useLiveSessionsQuery({ size: 6 }, { pollingInterval: POLL.liveSessionsMs });
  const { data: summary, isLoading: loadingSummary } = useMySummaryQuery();
  const { data: recent, isLoading: loadingRecent } = useMyAttendanceQuery({ size: 5 });

  return (
    <>
      <PageHeader title={`Hello, ${user?.name.split(' ')[0] ?? 'there'}`} description="Your attendance at a glance." />

      {!user?.has_active_device && (
        <Callout
          tone="warning"
          icon={HiOutlineDevicePhoneMobile}
          title="Register your phone to mark attendance"
          className="mb-6"
          action={<LinkButton to="/student/device" size="sm">Register</LinkButton>}
        >
          Attendance can only be marked from your registered device.
        </Callout>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="relative overflow-hidden bg-primary text-primary-fg lg:col-span-1">
          <div aria-hidden className="absolute -right-10 -bottom-10 size-48 rounded-pill bg-white/10" />
          <HiOutlineQrCode aria-hidden className="size-10" />
          <p className="mt-4 text-xl font-semibold">In a lecture?</p>
          <p className="mt-1 text-sm opacity-90">Scan the QR on the projector and confirm with your fingerprint.</p>
          <LinkButton to="/scan" variant="secondary" size="lg" icon={HiOutlineQrCode} className="mt-6 border-transparent" fullWidth>
            Scan QR
          </LinkButton>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Live lectures" description="Lectures currently accepting scans." />
          {!live ? (
            <Skeleton className="h-20" />
          ) : live.items.length === 0 ? (
            <EmptyState icon={HiOutlineSignal} title="No live lectures right now" className="py-6" />
          ) : (
            <ul className="divide-y divide-border">
              {live.items.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <Text weight="semibold">
                      {s.course_code} · {s.course_name}
                    </Text>
                    <Text tone="muted" size="xs">
                      {s.room ?? 'Room not set'} · started {formatTime(s.started_at)}
                    </Text>
                  </div>
                  <SessionStatusBadge status={s.status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <section className="mt-8">
        <div className="mb-4 flex items-center justify-between">
          <Text size="lg" weight="semibold">
            Attendance by course
          </Text>
        </div>
        {loadingSummary ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((i) => <Skeleton key={i} className="h-28" />)}
          </div>
        ) : summary?.length ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {summary.map((s) => <AttendanceSummaryCard key={s.course_id} summary={s} />)}
          </div>
        ) : (
          <Card>
            <EmptyState icon={HiOutlineChartBar} title="No attendance yet" description="Your per-course percentages appear after your first lecture." />
          </Card>
        )}
      </section>

      <Card padding="none" className="mt-8">
        <div className="p-5 pb-0 sm:p-6 sm:pb-0">
          <CardHeader
            title="Recent lectures"
            actions={<LinkButton to="/student/history" variant="ghost" size="sm" trailingIcon={HiOutlineArrowRight}>View all</LinkButton>}
          />
        </div>
        <MyAttendanceTable rows={recent?.items} loading={loadingRecent} />
      </Card>
    </>
  );
}
