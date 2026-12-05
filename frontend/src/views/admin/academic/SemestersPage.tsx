import { useState } from 'react';

import { academicApi } from '@/api';
import { SemesterFormModal } from '@/components/academic';
import { PageHeader, pageProps, ReasonModal, RowActions } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { term, termLc } from '@/config/institution';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Semester } from '@/types';
import { formatDate, getIconComponent, toAppError } from '@/utils';

export default function SemestersPage() {
  const { addToast } = useToastStore();
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Semester | null | undefined>(undefined);
  const [deleting, setDeleting] = useState<Semester | null>(null);
  const { data, loading } = useApiQuery(`semesters:${page}`, () => academicApi.semesters({ page, size: 20 }), { tags: ['semesters'] });
  const [makeCurrent] = useApiMutation(academicApi.makeCurrentSemester, ['semesters', 'offerings']);
  const [remove, removing] = useApiMutation(academicApi.deleteSemester, ['semesters']);

  const setCurrent = async (s: Semester) => {
    try {
      await makeCurrent(s.id);
      addToast({ message: `${s.name} is now the current ${termLc('semester')}`, variant: 'success' });
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  const columns: ColumnConfig<Semester>[] = [
    {
      key: 'name',
      header: term('semester'),
      customRender: (_v, s) => (
        <div>
          <Typography variant="body2" className="font-semibold">{s.name}</Typography>
          <Typography variant="caption" className="font-mono text-base-content/70">{s.code}</Typography>
        </div>
      ),
    },
    { key: 'start_date', header: 'Dates', customRender: (_v, s) => `${formatDate(s.start_date)} – ${formatDate(s.end_date)}` },
    {
      key: 'is_current',
      header: '',
      customRender: (_v, s) => (s.is_current ? <Badge size="sm" variant="primary">Current</Badge> : null),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, s) => (
        <RowActions
          actions={[
            { label: 'Edit', icon: 'Pencil', onClick: () => setEditing(s) },
            ...(s.is_current ? [] : [{ label: 'Make current', icon: 'CalendarCheck' as const, onClick: () => void setCurrent(s) }]),
            { label: 'Delete', icon: 'Trash', danger: true, onClick: () => setDeleting(s) },
          ]}
        />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title={term('semesters')}
        description={`The current ${termLc('semester')} is the default view for offerings, lectures and enrollments.`}
        actions={<Button icon={getIconComponent('Plus', 18)} onClick={() => setEditing(null)}>New semester</Button>}
      />
      <InfinityTable
        data={(data?.items ?? []) as Semester[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        emptyTitle={`No ${termLc('semesters')} yet`}
        emptyDescription={`Create the current ${termLc('semester')} first, then offer courses in it.`}
      />
      <SemesterFormModal isOpen={editing !== undefined} onClose={() => setEditing(undefined)} item={editing} />
      <ReasonModal
        isOpen={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        loading={removing}
        title={`Delete ${deleting?.name}?`}
        message={`Only possible while no course is offered in this ${termLc('semester')}.`}
        confirmText="Delete"
        variant="error"
        onConfirm={async () => {
          if (!deleting) return;
          try {
            await remove(deleting.id);
            addToast({ message: `${deleting.name} deleted`, variant: 'success' });
            setDeleting(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </div>
  );
}
