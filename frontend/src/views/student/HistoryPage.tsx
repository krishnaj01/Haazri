import { useState } from 'react';

import { attendanceApi } from '@/api';
import { MyAttendanceTable, PageHeader, pageProps } from '@/components/attendance';
import { Select } from '@/components/ui/Select';
import { useApiQuery } from '@/hooks/useApiQuery';
import type { AttendanceStatus } from '@/types';

const STATUS_TABS: { value: AttendanceStatus | 'ALL'; label: string }[] = [
  { value: 'ALL', label: 'All' },
  { value: 'CONFIRMED', label: 'Present' },
  { value: 'TEMPORARY', label: 'Checked in' },
  { value: 'EXPIRED', label: 'Incomplete' },
];

export default function HistoryPage() {
  const [status, setStatus] = useState<AttendanceStatus | 'ALL'>('ALL');
  const [courseId, setCourseId] = useState('');
  const [page, setPage] = useState(1);
  const { data: summary } = useApiQuery('attendance:summary', attendanceApi.summary, { tags: ['attendance'] });
  const { data, loading } = useApiQuery(
    `attendance:mine:${status}:${courseId}:${page}`,
    () => attendanceApi.mine({ status: status === 'ALL' ? undefined : status, offering_id: courseId || undefined, page, size: 20 }),
    { tags: ['attendance'] },
  );

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="My attendance" description="Every lecture you've scanned into." />
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div role="tablist" className="tabs tabs-box">
          {STATUS_TABS.map((t) => (
            <span
              key={t.value}
              role="tab"
              tabIndex={0}
              aria-selected={status === t.value}
              className={`tab ${status === t.value ? 'tab-active' : ''}`}
              onClick={() => {
                setStatus(t.value);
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
            options={(summary ?? []).map((c) => ({ value: c.offering_id, label: `${c.course_code} · ${c.course_name}` }))}
          />
        </div>
      </div>
      <MyAttendanceTable rows={data?.items} loading={loading} pagination={pageProps(data, setPage)} />
    </div>
  );
}
