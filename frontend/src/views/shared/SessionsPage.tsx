import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { academicApi, sessionsApi } from '@/api';
import { StartLectureModal } from '@/components/academic';
import { PageHeader, pageProps, SessionsTable } from '@/components/attendance';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import type { SessionStatus } from '@/types';
import { getIconComponent } from '@/utils';

const TABS = [
  { value: 'ALL', label: 'All', status: undefined },
  { value: 'LIVE', label: 'Live', status: ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION'] as SessionStatus[] },
  { value: 'CLOSED', label: 'Closed', status: ['CLOSED'] as SessionStatus[] },
] as const;

/** Professors see their own lectures, admins see all (scoping is server-side). */
export default function SessionsPage() {
  const role = useAuthStore((s) => s.user?.role);
  const isProfessor = role === 'PROFESSOR';
  const [params] = useSearchParams();
  const [tab, setTab] = useState<(typeof TABS)[number]['value']>('ALL');
  const [courseId, setCourseId] = useState(params.get('course') ?? '');
  const [page, setPage] = useState(1);
  const [starting, setStarting] = useState(false);
  const { data: courses } = useApiQuery('offerings:filter', () => academicApi.offerings({ size: 100 }), { tags: ['offerings'] });
  const status = TABS.find((t) => t.value === tab)?.status;
  const { data, loading } = useApiQuery(
    `sessions:${tab}:${courseId}:${page}`,
    () => sessionsApi.list({ status: status ? [...status] : undefined, offering_id: courseId || undefined, page, size: 20 }),
    { tags: ['sessions'] },
  );

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Lectures"
        description={isProfessor ? 'Every lecture you have run.' : 'All lectures across the institute.'}
        actions={isProfessor && <Button icon={getIconComponent('Play', 18)} onClick={() => setStarting(true)}>Start lecture</Button>}
      />
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div role="tablist" className="tabs tabs-box">
          {TABS.map((t) => (
            <span
              key={t.value}
              role="tab"
              tabIndex={0}
              aria-selected={tab === t.value}
              className={`tab ${tab === t.value ? 'tab-active' : ''}`}
              onClick={() => {
                setTab(t.value);
                setPage(1);
              }}
            >
              {t.label}
            </span>
          ))}
        </div>
        <div className="w-full sm:w-72">
          <Select
            placeholder="All courses"
            value={courseId}
            onChange={(v) => {
              setCourseId(String(v));
              setPage(1);
            }}
            options={(courses?.items ?? []).map((o) => ({ value: o.id, label: `${o.course.code} · ${o.semester.name}` }))}
          />
        </div>
      </div>
      <SessionsTable rows={data?.items} loading={loading} pagination={pageProps(data, setPage)} basePath={isProfessor ? '/professor/sessions' : '/admin/sessions'} />
      {isProfessor && <StartLectureModal isOpen={starting} onClose={() => setStarting(false)} />}
    </div>
  );
}
