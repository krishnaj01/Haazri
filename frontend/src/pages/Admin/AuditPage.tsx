import { AuditLogTable } from '@/components/domain/AuditLogTable';
import { PageHeader } from '@/components/layout/PageHeader';
import { Card, FormField, Input, Pagination, Select } from '@/components/ui';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import { useAuditLogQuery } from '@/services/api/endpoints/admin';
import { titleCase } from '@/utils/format';

const EVENT_TYPES = [
  'USER_LOGGED_IN', 'LOGIN_DENIED_DOMAIN', 'USER_REGISTERED', 'PROFESSOR_APPROVED', 'PROFESSOR_REJECTED',
  'USER_SUSPENDED', 'USER_REACTIVATED', 'REFRESH_TOKEN_REUSE', 'DEVICE_REGISTERED', 'DEVICE_CHANGE_REQUESTED',
  'DEVICE_CHANGE_APPROVED', 'DEVICE_CHANGE_REJECTED', 'DEVICE_REVOKED', 'REGISTRATION_WINDOW_OPENED',
  'CLONE_SUSPECTED', 'COURSE_CREATED', 'COURSE_UPDATED', 'COURSE_DELETED', 'SESSION_CREATED', 'SESSION_STARTED',
  'FINAL_VERIFICATION_STARTED', 'SESSION_CLOSED', 'START_ATTENDANCE_ACCEPTED', 'ATTENDANCE_CONFIRMED',
  'ATTENDANCE_EXPIRED', 'SCAN_REJECTED',
] as const;

/** `<input type="date">` gives YYYY-MM-DD; send whole-day bounds in local time. */
const dayStart = (d: string) => (d ? new Date(`${d}T00:00:00`).toISOString() : undefined);
const dayEnd = (d: string) => (d ? new Date(`${d}T23:59:59.999`).toISOString() : undefined);

export default function AuditPage() {
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters({ event_type: '', since: '', until: '' }, 50);
  const { data, isFetching } = useAuditLogQuery({
    page: query.page,
    size: query.size,
    event_type: filters.event_type || undefined,
    since: dayStart(filters.since),
    until: dayEnd(filters.until),
  });

  return (
    <>
      <PageHeader title="Audit log" description="Append-only record of every security-relevant action." />
      <Card padding="sm" className="mb-4 grid gap-3 sm:grid-cols-3">
        <FormField label="Event">
          <Select
            placeholder="All events"
            value={filters.event_type}
            onValueChange={(v) => setFilter('event_type', v)}
            options={EVENT_TYPES.map((e) => ({ value: e, label: titleCase(e) }))}
          />
        </FormField>
        <FormField label="From">
          <Input type="date" value={filters.since} onChange={(e) => setFilter('since', e.target.value)} />
        </FormField>
        <FormField label="To">
          <Input type="date" value={filters.until} onChange={(e) => setFilter('until', e.target.value)} />
        </FormField>
      </Card>
      <Card padding="none">
        <AuditLogTable rows={data?.items} loading={isFetching && !data} />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
    </>
  );
}
