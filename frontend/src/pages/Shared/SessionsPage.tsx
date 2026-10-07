import { HiOutlinePlay } from 'react-icons/hi2';
import { useSearchParams } from 'react-router';

import { SessionsTable } from '@/components/domain/SessionsTable';
import { StartLectureModal } from '@/components/domain/StartLectureModal';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button, Card, Pagination, Select, Tabs } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useDisclosure } from '@/hooks/useDisclosure';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import { useCoursesQuery } from '@/services/api/endpoints/courses';
import { useSessionsQuery } from '@/services/api/endpoints/sessions';
import type { SessionStatus } from '@/types/domain';

const TABS = [
  { value: 'ALL', label: 'All' },
  { value: 'LIVE', label: 'Live' },
  { value: 'CLOSED', label: 'Closed' },
] as const;
const STATUS_FOR: Record<(typeof TABS)[number]['value'], SessionStatus[] | undefined> = {
  ALL: undefined,
  LIVE: ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION'],
  CLOSED: ['CLOSED'],
};

/** Professors see their own lectures, admins see every lecture (scoping is server-side). */
export default function SessionsPage() {
  const { user } = useAuth();
  const isProfessor = user?.role === 'PROFESSOR';
  const [params] = useSearchParams();
  const startModal = useDisclosure();
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters<{ tab: (typeof TABS)[number]['value']; course_id: string }>({
    tab: 'ALL',
    course_id: params.get('course') ?? '',
  });
  const { data: courses } = useCoursesQuery({ size: 100 });
  const { data, isFetching } = useSessionsQuery({
    page: query.page,
    size: query.size,
    status: STATUS_FOR[filters.tab],
    course_id: filters.course_id || undefined,
  });

  return (
    <>
      <PageHeader
        title="Lectures"
        description={isProfessor ? 'Every lecture you have run.' : 'All lectures across the institute.'}
        actions={isProfessor && <Button icon={HiOutlinePlay} onClick={() => startModal.open()}>Start lecture</Button>}
      />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Tabs label="Lecture status" items={TABS} value={filters.tab} onChange={(v) => setFilter('tab', v)} />
        <Select
          aria-label="Filter by course"
          className="min-w-56"
          placeholder="All courses"
          value={filters.course_id}
          onValueChange={(v) => setFilter('course_id', v)}
          options={(courses?.items ?? []).map((c) => ({ value: c.id, label: `${c.code} · ${c.name}` }))}
        />
      </div>
      <Card padding="none">
        <SessionsTable rows={data?.items} loading={isFetching && !data} basePath={isProfessor ? '/professor/sessions' : '/admin/sessions'} />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
      {isProfessor && <StartLectureModal open={startModal.isOpen} onClose={startModal.close} />}
    </>
  );
}
