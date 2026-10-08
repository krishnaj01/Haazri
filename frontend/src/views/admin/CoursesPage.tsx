import { useState } from 'react';

import { coursesApi } from '@/api';
import { CourseFormModal, PageHeader, pageProps, ReasonModal } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Dropdown } from '@/components/ui/Dropdown';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Course } from '@/types';
import { getIconComponent, toAppError } from '@/utils';

export default function CoursesPage() {
  const { addToast } = useToastStore();
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Course | null | undefined>(undefined); // undefined = closed, null = new
  const [deleting, setDeleting] = useState<Course | null>(null);
  const { data, loading } = useApiQuery(`courses:admin:${q}:${page}`, () => coursesApi.list({ q: q || undefined, page, size: 20 }), { tags: ['courses'] });
  const [update] = useApiMutation(coursesApi.update, ['courses']);
  const [remove, removing] = useApiMutation(coursesApi.remove, ['courses']);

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
          <Typography variant="caption" className="text-base-content/60">{c.name}</Typography>
        </div>
      ),
    },
    { key: 'semester', header: 'Semester' },
    { key: 'professor', header: 'Professor', customRender: (_v, c) => c.professor?.name ?? <span className="text-xs text-base-content/50">Unknown</span> },
    { key: 'is_active', header: 'Status', customRender: (_v, c) => <Badge size="sm" variant={c.is_active ? 'success' : 'neutral'} outline>{c.is_active ? 'Active' : 'Inactive'}</Badge> },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, c) => (
        <Dropdown
          position="left"
          trigger={<Button size="xs" variant="ghost" square aria-label={`Actions for ${c.code}`} icon={getIconComponent('Settings', 14)} />}
          items={[
            { label: 'Edit', onClick: () => setEditing(c) },
            { label: c.is_active ? 'Deactivate' : 'Activate', onClick: () => void toggleActive(c) },
            { label: 'Delete', onClick: () => setDeleting(c) },
          ]}
        />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Courses"
        description="Create courses and assign each to a professor."
        actions={<Button icon={getIconComponent('Plus', 18)} onClick={() => setEditing(null)}>New course</Button>}
      />
      <InfinityTable
        data={(data?.items ?? []) as Course[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[{ type: 'search', key: 'q', label: 'Search', placeholder: 'Code or name', value: q, onChange: (v: string) => { setQ(v); setPage(1); } }]}
        emptyTitle="No courses yet"
        emptyDescription="Create the first course to get started."
      />
      <CourseFormModal isOpen={editing !== undefined} onClose={() => setEditing(undefined)} course={editing} />
      <ReasonModal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        loading={removing}
        title={`Delete ${deleting?.code}?`}
        message="Only possible if no lecture has been held. Otherwise deactivate the course."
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
