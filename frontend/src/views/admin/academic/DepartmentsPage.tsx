import { useState } from 'react';

import { academicApi } from '@/api';
import { DepartmentFormModal } from '@/components/academic';
import { PageHeader, pageProps, ReasonModal } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Button } from '@/components/ui/Button';
import { Dropdown } from '@/components/ui/Dropdown';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Department } from '@/types';
import { formatDate, getIconComponent, toAppError } from '@/utils';

export default function DepartmentsPage() {
  const { addToast } = useToastStore();
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Department | null | undefined>(undefined);
  const [deleting, setDeleting] = useState<Department | null>(null);
  const { data, loading } = useApiQuery(`departments:${q}:${page}`, () => academicApi.departments({ q: q || undefined, page, size: 20 }), {
    tags: ['departments'],
  });
  const [remove, removing] = useApiMutation(academicApi.deleteDepartment, ['departments']);

  const columns: ColumnConfig<Department>[] = [
    { key: 'code', header: 'Code', customRender: (_v, d) => <span className="font-semibold">{d.code}</span> },
    { key: 'name', header: 'Name' },
    { key: 'created_at', header: 'Added', customRender: (_v, d) => formatDate(d.created_at) },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, d) => (
        <Dropdown
          position="left"
          trigger={<Button size="xs" variant="ghost" square aria-label={`Actions for ${d.code}`} icon={getIconComponent('Settings', 14)} />}
          items={[
            { label: 'Rename', onClick: () => setEditing(d) },
            { label: 'Delete', onClick: () => setDeleting(d) },
          ]}
        />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="Departments"
        description="Used by the course catalog and by student and professor profiles."
        actions={<Button icon={getIconComponent('Plus', 18)} onClick={() => setEditing(null)}>New department</Button>}
      />
      <InfinityTable
        data={(data?.items ?? []) as Department[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[{ type: 'search', key: 'q', label: 'Search', placeholder: 'Code or name', value: q, onChange: (v: string) => { setQ(v); setPage(1); } }]}
        emptyTitle="No departments yet"
        emptyDescription="Add one here or upload a CSV under Imports."
      />
      <DepartmentFormModal isOpen={editing !== undefined} onClose={() => setEditing(undefined)} item={editing} />
      <ReasonModal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        loading={removing}
        title={`Delete ${deleting?.code}?`}
        message="Only possible while no course or person uses this department."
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
