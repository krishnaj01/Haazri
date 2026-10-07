import { MyAttendanceTable } from '@/components/domain/AttendanceTables';
import { PageHeader } from '@/components/layout/PageHeader';
import { Card, Pagination, Select, Tabs } from '@/components/ui';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import { useMyAttendanceQuery, useMySummaryQuery } from '@/services/api/endpoints/attendance';
import type { AttendanceStatus } from '@/types/domain';

const STATUS_TABS = [
  { value: 'ALL', label: 'All' },
  { value: 'CONFIRMED', label: 'Present' },
  { value: 'TEMPORARY', label: 'Checked in' },
  { value: 'EXPIRED', label: 'Incomplete' },
] as const;

type StatusFilter = AttendanceStatus | 'ALL';

export default function HistoryPage() {
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters<{ status: StatusFilter; course_id: string }>({
    status: 'ALL',
    course_id: '',
  });
  const { data: summary } = useMySummaryQuery();
  const { data, isFetching } = useMyAttendanceQuery({
    ...query,
    status: filters.status === 'ALL' ? undefined : filters.status,
    course_id: filters.course_id || undefined,
  });

  return (
    <>
      <PageHeader title="My attendance" description="Every lecture you've scanned into." />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Tabs label="Filter by status" items={STATUS_TABS} value={filters.status} onChange={(v) => setFilter('status', v)} />
        <Select
          aria-label="Filter by course"
          className="min-w-56"
          placeholder="All courses"
          value={filters.course_id}
          onValueChange={(v) => setFilter('course_id', v)}
          options={(summary ?? []).map((c) => ({ value: c.course_id, label: `${c.course_code} · ${c.course_name}` }))}
        />
      </div>
      <Card padding="none">
        <MyAttendanceTable rows={data?.items} loading={isFetching && !data} />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
    </>
  );
}
