import { attendanceApi, sessionsApi } from '@/api';
import { AttendanceSummaryCard, MyAttendanceTable, PageHeader, SessionStatusBadge } from '@/components/attendance';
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
  const { data: live } = useApiQuery('sessions:live', () => sessionsApi.live({ size: 6 }), { pollMs: POLL.liveSessionsMs, tags: ['sessions'] });
  const { data: summary, loading: loadingSummary } = useApiQuery('attendance:summary', attendanceApi.summary, { tags: ['attendance'] });
  const { data: recent, loading: loadingRecent } = useApiQuery('attendance:recent', () => attendanceApi.mine({ size: 5 }), { tags: ['attendance'] });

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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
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

        <Card bordered className="shadow-sm lg:col-span-2">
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
                      <Typography variant="body2" className="font-semibold">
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

      <section className="mt-8">
        <Typography variant="h5" className="mb-4 font-semibold">
          Attendance by course
        </Typography>
        {loadingSummary ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((i) => <div key={i} className="skeleton h-28" />)}
          </div>
        ) : summary?.length ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {summary.map((s) => <AttendanceSummaryCard key={s.offering_id} summary={s} />)}
          </div>
        ) : (
          <Typography variant="body2" className="text-base-content/60">
            Your per-course percentages appear after your first lecture.
          </Typography>
        )}
      </section>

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
