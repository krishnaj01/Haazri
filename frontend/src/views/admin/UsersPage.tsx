import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { adminApi } from '@/api';
import { DeviceHistoryModal, PageHeader, pageProps, ReasonModal, RoleBadge, RowActions, UserCell, UserStatusBadge, type RowAction } from '@/components/attendance';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import { ROLES, USER_STATUSES, type Role, type UserDetail, type UserStatus } from '@/types';
import { formatRelative, titleCase, toAppError } from '@/utils';

export default function UsersPage() {
  const navigate = useNavigate();
  const { addToast } = useToastStore();
  const [q, setQ] = useState('');
  const [role, setRole] = useState<Role | ''>('');
  const [status, setStatus] = useState<UserStatus | ''>('');
  const [page, setPage] = useState(1);
  const [suspending, setSuspending] = useState<UserDetail | null>(null);
  const [devicesFor, setDevicesFor] = useState<string | null>(null);
  const { data, loading } = useApiQuery(
    `users:${q}:${role}:${status}:${page}`,
    () => adminApi.users({ q: q || undefined, role: role || undefined, status: status || undefined, page, size: 20 }),
    { tags: ['users'] },
  );
  const [change, saving] = useApiMutation(adminApi.changeStatus, ['users', 'stats']);

  const act = async (u: UserDetail, action: 'suspend' | 'reactivate', reason?: string) => {
    try {
      await change(u.id, action, reason);
      addToast({ message: `${u.name} ${action === 'suspend' ? 'suspended' : 'reactivated'}`, variant: 'success' });
      setSuspending(null);
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    }
  };

  const columns: ColumnConfig<UserDetail>[] = [
    { key: 'name', header: 'User', customRender: (_v, u) => <UserCell name={u.name} email={u.email} avatarUrl={u.avatar_url} /> },
    { key: 'role', header: 'Role', className: 'hidden sm:table-cell', customRender: (_v, u) => (u.role ? <RoleBadge role={u.role} /> : <span className="text-xs text-base-content/50">Not chosen</span>) },
    { key: 'status', header: 'Status', className: 'hidden sm:table-cell', customRender: (_v, u) => <UserStatusBadge status={u.status} /> },
    { key: 'devices_used', header: 'Devices', align: 'center', className: 'hidden md:table-cell',  customRender: (_v, u) => (u.role === 'STUDENT' ? u.devices_used : '—') },
    {
      key: 'last_login_at',
      header: 'Last sign-in',
      className: 'hidden md:table-cell',
      customRender: (_v, u) => (
        <Typography variant="caption" className="text-base-content/60">
          {u.last_login_at ? formatRelative(u.last_login_at) : 'Never'}
        </Typography>
      ),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, u) => {
        const actions: RowAction[] = [
          ...(u.role === 'STUDENT'
            ? [
                { label: 'View attendance', icon: 'TrendingUp' as const, onClick: () => navigate(`/admin/students/${u.id}`) },
                { label: 'Device history', icon: 'History' as const, onClick: () => setDevicesFor(u.id) },
              ]
            : []),
          ...(u.role !== 'ADMIN' && (u.status === 'ACTIVE' || u.status === 'PENDING_APPROVAL')
            ? [{ label: 'Suspend', icon: 'Ban' as const, danger: true, onClick: () => setSuspending(u) }]
            : []),
          ...(u.role !== 'ADMIN' && (u.status === 'SUSPENDED' || u.status === 'REJECTED')
            ? [{ label: 'Reactivate', icon: 'RotateCcw' as const, disabled: saving, onClick: () => void act(u, 'reactivate') }]
            : []),
        ];
        return actions.length ? <RowActions actions={actions} /> : null;
      },
    },
  ];

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="Users" description="Everyone who has signed in with an institute account." />
      <InfinityTable
        data={(data?.items ?? []) as UserDetail[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        filters={[
          { type: 'search', key: 'q', label: 'Search', placeholder: 'Name or email', value: q, onChange: (v: string) => { setQ(v); setPage(1); } },
          {
            type: 'select', key: 'role', label: 'Role', placeholder: 'All roles', value: role,
            options: ROLES.map((r) => ({ value: r, label: titleCase(r) })),
            onChange: (v: string) => { setRole(v as Role | ''); setPage(1); },
          },
          {
            type: 'select', key: 'status', label: 'Status', placeholder: 'All statuses', value: status,
            options: USER_STATUSES.map((s) => ({ value: s, label: titleCase(s) })),
            onChange: (v: string) => { setStatus(v as UserStatus | ''); setPage(1); },
          },
        ]}
        emptyTitle="No users match these filters"
      />
      <ReasonModal
        isOpen={Boolean(suspending)}
        onClose={() => setSuspending(null)}
        loading={saving}
        title={`Suspend ${suspending?.name}?`}
        message="They are signed out everywhere and cannot use the system until reactivated."
        confirmText="Suspend"
        variant="error"
        reason={{ label: 'Reason', required: true }}
        onConfirm={(reason) => (suspending ? act(suspending, 'suspend', reason) : undefined)}
      />
      <DeviceHistoryModal studentId={devicesFor} onClose={() => setDevicesFor(null)} />
    </div>
  );
}
