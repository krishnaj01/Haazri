import { useState } from 'react';

import { adminApi } from '@/api';
import { AuditLogTable, PageHeader, pageProps } from '@/components/attendance';
import { useApiQuery } from '@/hooks/useApiQuery';
import { titleCase } from '@/utils';

const EVENT_TYPES = [
  'USER_LOGGED_IN', 'LOGIN_DENIED_DOMAIN', 'USER_REGISTERED', 'PROFESSOR_APPROVED', 'PROFESSOR_REJECTED', 'USER_SUSPENDED',
  'USER_REACTIVATED', 'REFRESH_TOKEN_REUSE', 'DEVICE_REGISTERED', 'DEVICE_CHANGE_REQUESTED', 'DEVICE_CHANGE_APPROVED',
  'DEVICE_CHANGE_REJECTED', 'DEVICE_REVOKED', 'REGISTRATION_WINDOW_OPENED', 'CLONE_SUSPECTED', 'COURSE_CREATED', 'COURSE_UPDATED',
  'COURSE_DELETED', 'SESSION_CREATED', 'SESSION_STARTED', 'FINAL_VERIFICATION_STARTED', 'SESSION_CLOSED',
  'START_ATTENDANCE_ACCEPTED', 'ATTENDANCE_CONFIRMED', 'ATTENDANCE_EXPIRED', 'SCAN_REJECTED',
];

const dayStart = (d: string) => (d ? new Date(`${d}T00:00:00`).toISOString() : undefined);
const dayEnd = (d: string) => (d ? new Date(`${d}T23:59:59.999`).toISOString() : undefined);

export default function AuditPage() {
  const [eventType, setEventType] = useState('');
  const [range, setRange] = useState<{ start: string; end: string }>({ start: '', end: '' });
  const [page, setPage] = useState(1);
  const { data, loading } = useApiQuery(
    `audit:${eventType}:${range.start}:${range.end}:${page}`,
    () => adminApi.audit({ event_type: eventType || undefined, since: dayStart(range.start), until: dayEnd(range.end), page, size: 50 }),
    { tags: ['audit'] },
  );

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="Audit log" description="Append-only record of every security-relevant action." />
      <AuditLogTable
        rows={data?.items}
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[
          {
            type: 'select', key: 'event', label: 'Event', placeholder: 'All events', value: eventType,
            options: EVENT_TYPES.map((e) => ({ value: e, label: titleCase(e) })),
            onChange: (v: string) => { setEventType(v); setPage(1); },
          },
          {
            type: 'dateRange', key: 'range', label: 'Date range', value: range,
            onChange: (v: { start: string; end: string } | null) => { setRange(v ?? { start: '', end: '' }); setPage(1); },
          },
        ]}
      />
    </div>
  );
}
