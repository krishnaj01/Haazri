import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { academicApi } from '@/api';
import { OfferingFormModal } from '@/components/academic';
import { PageHeader, pageProps, RowActions } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { term, termLc } from '@/config/institution';
import { useApiQuery } from '@/hooks/useApiQuery';
import type { Offering } from '@/types';
import { getIconComponent } from '@/utils';

const CURRENT = '';
const ALL = 'all';

export default function OfferingsPage() {
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const [semester, setSemester] = useState(CURRENT);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const { data: semesters } = useApiQuery('semesters:all', () => academicApi.semesters({ size: 100 }), { tags: ['semesters'] });
  const { data, loading } = useApiQuery(
    `offerings:${q}:${semester}:${page}`,
    () =>
      academicApi.offerings({
        q: q || undefined,
        current: semester === CURRENT,
        semester_id: semester && semester !== ALL ? semester : undefined,
        page,
        size: 20,
      }),
    { tags: ['offerings'] },
  );
  const current = semesters?.items.find((s) => s.is_current);

  const columns: ColumnConfig<Offering>[] = [
    {
      key: 'course',
      header: 'Course',
      customRender: (_v, o) => (
        <div>
          <Typography variant="body2" className="font-semibold">{o.course.code}</Typography>
          <Typography variant="caption" className="text-base-content/70">{o.course.name}</Typography>
        </div>
      ),
    },
    { key: 'semester', header: term('semester'), className: 'hidden md:table-cell', customRender: (_v, o) => o.semester.name },
    {
      key: 'professors',
      header: term('professors'),
      className: 'hidden sm:table-cell',
      customRender: (_v, o) => (
        <div className="flex flex-wrap gap-1">
          {o.professors.map((p) => (
            <Badge key={p.id} size="sm" variant={p.is_primary ? 'primary' : 'ghost'} outline={p.is_primary}>
              {p.name}
            </Badge>
          ))}
        </div>
      ),
    },
    { key: 'enrolled_count', header: 'Enrolled', align: 'center' },
    {
      key: 'is_active',
      header: 'Status',
      className: 'hidden md:table-cell',
      customRender: (_v, o) => <Badge size="sm" variant={o.is_active ? 'success' : 'neutral'} outline>{o.is_active ? 'Active' : 'Inactive'}</Badge>,
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, o) => (
        <RowActions actions={[{ label: 'Manage offering', icon: 'Pencil', onClick: () => navigate(`/admin/offerings/${o.id}`) }]} />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Course offerings"
        description={`A course taught in a ${termLc('semester')}, its ${termLc('professors')} and its enrolled ${termLc('students')}.`}
        actions={
          <Button icon={getIconComponent('Plus', 18)} onClick={() => setCreating(true)}>
            Offer a course
          </Button>
        }
      />
      <InfinityTable
        data={(data?.items ?? []) as Offering[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        onRowClick={(o) => navigate(`/admin/offerings/${o.id}`)}
        filters={[
          { type: 'search', key: 'q', label: 'Search', placeholder: 'Course code or name', value: q, onChange: (v: string) => { setQ(v); setPage(1); } },
          {
            type: 'select',
            key: 'semester',
            label: term('semester'),
            value: semester,
            options: [
              { value: CURRENT, label: current ? `Current (${current.name})` : `Current ${termLc('semester')}` },
              { value: ALL, label: `All ${termLc('semesters')}` },
              ...(semesters?.items ?? []).map((s) => ({ value: s.id, label: s.name })),
            ],
            onChange: (v: string) => { setSemester(v); setPage(1); },
          },
        ]}
        emptyTitle="No offerings"
        emptyDescription={current ? `Offer a course in this ${termLc('semester')}, or upload offerings as a CSV.` : `Mark a ${termLc('semester')} as current under ${term('semesters')} first.`}
      />
      <OfferingFormModal isOpen={creating} onClose={() => setCreating(false)} defaultSemesterId={current?.id} />
    </div>
  );
}
