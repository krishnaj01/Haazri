import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { academicApi } from '@/api';
import { PROGRAMS, ProfileFormModal } from '@/components/academic';
import { PageHeader, pageProps, RoleBadge, RowActions, UserCell } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { useApiQuery } from '@/hooks/useApiQuery';
import type { AcademicProfile, Program } from '@/types';

type RoleFilter = '' | 'STUDENT' | 'PROFESSOR';

export default function PeoplePage() {
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const [role, setRole] = useState<RoleFilter>('STUDENT');
  const [dept, setDept] = useState('');
  const [program, setProgram] = useState<Program | ''>('');
  const [batch, setBatch] = useState('');
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<AcademicProfile | null>(null);
  const { data: departments } = useApiQuery('departments:all', () => academicApi.departments({ size: 100 }), { tags: ['departments'] });
  const { data, loading } = useApiQuery(
    `profiles:${q}:${role}:${dept}:${program}:${batch}:${page}`,
    () =>
      academicApi.profiles({
        q: q || undefined,
        role: role || undefined,
        department_id: dept || undefined,
        program: program || undefined,
        batch_year: batch ? Number(batch) : undefined,
        page,
        size: 20,
      }),
    { tags: ['profiles'] },
  );
  const reset = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setPage(1);
  };

  const columns: ColumnConfig<AcademicProfile>[] = [
    { key: 'name', header: 'Person', customRender: (_v, p) => <UserCell name={p.name} email={p.email} avatarUrl={p.avatar_url} /> },
    { key: 'role', header: 'Role', className: 'hidden md:table-cell', customRender: (_v, p) => <RoleBadge role={p.role} /> },
    { key: 'roll_no', header: 'Roll no', className: 'hidden sm:table-cell', customRender: (_v, p) => <span className="font-mono text-xs">{p.roll_no ?? '—'}</span> },
    { key: 'department', header: 'Department', className: 'hidden sm:table-cell', customRender: (_v, p) => p.department?.code ?? '—' },
    {
      key: 'program',
      header: 'Program / designation',
      className: 'hidden md:table-cell',
      customRender: (_v, p) => (p.role === 'STUDENT' ? (p.program ?? '—') : (p.designation ?? '—')),
    },
    { key: 'batch_year', header: 'Batch', align: 'center', className: 'hidden md:table-cell',  customRender: (_v, p) => p.batch_year ?? '—' },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, p) => (
<RowActions
          actions={[
            ...(p.role === 'STUDENT' ? [{ label: 'View attendance', icon: 'TrendingUp' as const, onClick: () => navigate(`/admin/students/${p.user_id}`) }] : []),
            { label: 'Edit', icon: 'Pencil', onClick: () => setEditing(p) },
          ]}
        />
      ),
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        title="People"
        description="Academic records of students and professors. Upload them by email under Imports — names and photos come from Google when each person first signs in."
      />
      <InfinityTable
        data={(data?.items ?? []) as AcademicProfile[] & Record<string, unknown>[]}
        columns={columns}
        rowIdKey="user_id"
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[
          { type: 'search', key: 'q', label: 'Search', placeholder: 'Email or roll number', value: q, onChange: reset(setQ) },
          {
            type: 'select',
            key: 'role',
            label: 'Role',
            value: role,
            options: [
              { value: '', label: 'Everyone' },
              { value: 'STUDENT', label: 'Students' },
              { value: 'PROFESSOR', label: 'Professors' },
            ],
            onChange: reset((v: string) => setRole(v as RoleFilter)),
          },
          {
            type: 'select',
            key: 'department',
            label: 'Department',
            placeholder: 'All departments',
            value: dept,
            options: [{ value: '', label: 'All departments' }, ...(departments?.items ?? []).map((d) => ({ value: d.id, label: d.code }))],
            onChange: reset(setDept),
          },
          {
            type: 'select',
            key: 'program',
            label: 'Program',
            value: program,
            options: [{ value: '', label: 'All programs' }, ...PROGRAMS],
            onChange: reset((v: string) => setProgram(v as Program | '')),
          },
          {
            type: 'select',
            key: 'batch',
            label: 'Batch',
            value: batch,
            options: [
              { value: '', label: 'All batches' },
              ...Array.from({ length: 8 }, (_, i) => String(new Date().getFullYear() - i)).map((y) => ({ value: y, label: y })),
            ],
            onChange: reset(setBatch),
          },
        ]}
        emptyTitle="No academic records"
        emptyDescription="Upload students and professors under Imports."
      />
      <ProfileFormModal isOpen={Boolean(editing)} onClose={() => setEditing(null)} profile={editing} />
    </div>
  );
}
