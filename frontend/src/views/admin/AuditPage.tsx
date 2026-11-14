import { useState } from 'react';

import { adminApi } from '@/api';
import { AuditLogTable, PageHeader, pageProps } from '@/components/attendance';
import { useApiQuery } from '@/hooks/useApiQuery';
import { titleCase } from '@/utils';

// Every AuditEventType (backend/shared/common/audit.py), in the backend's order (grouped by area).
const EVENT_TYPES = [
  'USER_LOGGED_IN', 'LOGIN_DENIED_DOMAIN', 'USER_REGISTERED', 'PROFESSOR_APPROVED', 'PROFESSOR_REJECTED',
  'USER_SUSPENDED', 'USER_REACTIVATED', 'REFRESH_TOKEN_REUSE', 'USER_PROVISIONED', 'DEVICE_REGISTERED',
  'DEVICE_CHANGE_REQUESTED', 'DEVICE_CHANGE_APPROVED', 'DEVICE_CHANGE_REJECTED', 'DEVICE_REVOKED',
  'REGISTRATION_WINDOW_OPENED', 'CLONE_SUSPECTED', 'COURSE_CREATED', 'COURSE_UPDATED', 'COURSE_DELETED',
  'DEPARTMENT_CREATED', 'DEPARTMENT_UPDATED', 'DEPARTMENT_DELETED', 'SEMESTER_CREATED', 'SEMESTER_UPDATED',
  'SEMESTER_DELETED', 'OFFERING_CREATED', 'OFFERING_UPDATED', 'OFFERING_DELETED', 'OFFERING_PROFESSORS_SET',
  'ENROLLMENT_ADDED', 'ENROLLMENT_REMOVED', 'PROFILE_UPDATED', 'BULK_IMPORT_COMMITTED', 'SESSION_CREATED',
  'SESSION_STARTED', 'CHECK_IN_REOPENED', 'CHECK_IN_STOPPED', 'FINAL_VERIFICATION_STARTED', 'SESSION_CLOSED',
  'START_ATTENDANCE_ACCEPTED', 'ATTENDANCE_CONFIRMED', 'ATTENDANCE_EXPIRED', 'ATTENDANCE_MARKED_MANUALLY',
  'SCAN_REJECTED',
];

interface DayRange {
  startDate: Date | null;
  endDate: Date | null;
}
const NO_RANGE: DayRange = { startDate: null, endDate: null };
/** Local-day bounds as ISO instants; until = end of the last selected day (inclusive). */
const dayStart = (d: Date | null) =>
  d ? new Date(d.getFullYear(), d.getMonth(), d.getDate()).toISOString() : undefined;
const dayEnd = (d: Date | null) =>
  d ? new Date(d.getFullYear(), d.getMonth(), d.getDate(), 23, 59, 59, 999).toISOString() : undefined;

export default function AuditPage() {
  const [eventType, setEventType] = useState('');
  // DatePicker's shape: { startDate, endDate } (Dates). While only a start is picked, filter from it onwards.
  const [range, setRange] = useState<DayRange>(NO_RANGE);
  const since = dayStart(range.startDate);
  const until = dayEnd(range.endDate);
  const [page, setPage] = useState(1);
  const { data, loading } = useApiQuery(
    `audit:${eventType}:${since ?? ''}:${until ?? ''}:${page}`,
    () => adminApi.audit({ event_type: eventType || undefined, since, until, page, size: 50 }),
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
            type: 'select', key: 'event', label: 'Event', placeholder: 'All events', value: eventType, width: 'sm:w-72',
            options: EVENT_TYPES.map((e) => ({ value: e, label: titleCase(e) })),
            onChange: (v: string) => { setEventType(v); setPage(1); },
          },
          {
            type: 'dateRange', key: 'range', label: 'Date range', value: range,
            onChange: (v: DayRange | null) => { setRange(v ?? NO_RANGE); setPage(1); },
          },
        ]}
      />
    </div>
  );
}
