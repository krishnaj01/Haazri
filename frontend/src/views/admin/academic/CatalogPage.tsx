import { useState } from 'react';

import { academicApi } from '@/api';
import { CourseFormModal } from '@/components/academic';
import { PageHeader, pageProps, ReasonModal, RowActions } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { term, termLc } from '@/config/institution';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Course } from '@/types';
import { getIconComponent, toAppError } from '@/utils';

export default function CatalogPage() {
  const { addToast } = useToastStore();
  const [q, setQ] = useState('');
  const [dept, setDept] = useState('');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Course | null | undefined>(undefined);
  const [deleting, setDeleting] = useState<Course | null>(null);
  const { data: departments } = useApiQuery('departments:all', () => academicApi.departments({ size: 100 }), { tags: ['departments'] });
  const { data, loading } = useApiQuery(
    `courses:${q}:${dept}:${page}`,
    () => academicApi.courses({ q: q || undefined, department_id: dept || undefined, page, size: 20 }),
    { tags: ['courses'] },
  );
  const [update] = useApiMutation(academicApi.updateCourse, ['courses', 'offerings']);
  const [remove, removing] = useApiMutation(academicApi.deleteCourse, ['courses']);

  const toggleActive = async (c: Course) => {
    try {
      await update(c.id, { is_active: !c.is_active });
      addToast({ message: `${c.code} ${c.is_active ? 'deactivated' : 'activated'}`, variant: 'success' });
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  const columns: ColumnConfig<Course>[] = [
    {
      key: 'code',
      header: 'Course',
      customRender: (_v, c) => (
        <div>
          <Typography variant="body2" className="font-semibold">{c.code}</Typography>
          <Typography variant="caption" className="text-base-content/70">{c.name}</Typography>
        </div>
      ),
    },
    { key: 'department', header: term('department'), className: 'hidden md:table-cell', customRender: (_v, c) => c.department?.code ?? '—' },
    { key: 'credits', header: 'Credits', align: 'center', className: 'hidden md:table-cell',  customRender: (_v, c) => c.credits ?? '—' },
    { key: 'offerings_count', header: 'Offered', align: 'center', className: 'hidden md:table-cell',  customRender: (_v, c) => `${c.offerings_count}×` },
    {
      key: 'is_active',
      header: 'Status',
      customRender: (_v, c) => <Badge size="sm" variant={c.is_active ? 'success' : 'neutral'} outline>{c.is_active ? 'Active' : 'Inactive'}</Badge>,
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, c) => (
        <RowActions
          actions={[
            { label: 'Edit', icon: 'Pencil', onClick: () => setEditing(c) },
            { label: c.is_active ? 'Deactivate' : 'Activate', icon: 'Power', onClick: () => void toggleActive(c) },
            { label: 'Delete', icon: 'Trash', danger: true, onClick: () => setDeleting(c) },
          ]}
        />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Course catalog"
        description={`Every course the institute teaches. Offer a course in a ${termLc('semester')} from Offerings — the same course can run every ${termLc('semester')}.`}
        actions={<Button icon={getIconComponent('Plus', 18)} onClick={() => setEditing(null)}>New course</Button>}
      />
      <InfinityTable
        data={(data?.items ?? []) as Course[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[
          { type: 'search', key: 'q', label: 'Search', placeholder: 'Code or name', value: q, onChange: (v: string) => { setQ(v); setPage(1); } },
          {
            type: 'select',
            key: 'department',
            label: term('department'),
            placeholder: `All ${termLc('departments')}`,
            value: dept,
            options: (departments?.items ?? []).map((d) => ({ value: d.id, label: d.code })),
            onChange: (v: string) => { setDept(v); setPage(1); },
          },
        ]}
        emptyTitle="No courses yet"
        emptyDescription="Add courses here or upload the catalog as a CSV under Imports."
      />
      <CourseFormModal isOpen={editing !== undefined} onClose={() => setEditing(undefined)} item={editing} />
      <ReasonModal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        loading={removing}
        title={`Delete ${deleting?.code}?`}
        message="Only possible if the course was never offered. Otherwise deactivate it."
        confirmText="Delete"
        variant="error"
        onConfirm={async () => {
          if (!deleting) return;
          try {
            await remove(deleting.id);
            addToast({ message: `${deleting.code} deleted`, variant: 'success' });
            setDeleting(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </div>
  );
}
