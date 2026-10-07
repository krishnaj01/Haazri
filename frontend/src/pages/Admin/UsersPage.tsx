import { HiOutlineArrowPath, HiOutlineDevicePhoneMobile, HiOutlineEllipsisVertical, HiOutlineNoSymbol } from 'react-icons/hi2';

import { DeviceHistoryModal } from '@/components/domain/DeviceHistoryModal';
import { RoleBadge, UserStatusBadge } from '@/components/domain/StatusBadges';
import { UserCell } from '@/components/domain/UserCell';
import { PageHeader } from '@/components/layout/PageHeader';
import {
  Card,
  ConfirmDialog,
  DataTable,
  IconButton,
  Menu,
  Pagination,
  SearchInput,
  Select,
  Text,
  useToast,
  type Column,
  type MenuItem,
} from '@/components/ui';
import { useDisclosure } from '@/hooks/useDisclosure';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import { useChangeUserStatusMutation, useUsersQuery } from '@/services/api/endpoints/admin';
import type { UserDetail } from '@/types/api';
import { ROLES, USER_STATUSES, type Role, type UserStatus } from '@/types/domain';
import { toAppError } from '@/utils/errors';
import { formatRelative, titleCase } from '@/utils/format';

type Filters = { q: string; role: Role | ''; status: UserStatus | '' };

export default function UsersPage() {
  const toast = useToast();
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters<Filters>({ q: '', role: '', status: '' });
  const { data, isFetching } = useUsersQuery({
    ...query,
    role: filters.role || undefined,
    status: filters.status || undefined,
    q: filters.q || undefined,
  });
  const [change, { isLoading: saving }] = useChangeUserStatusMutation();
  const suspendDialog = useDisclosure<UserDetail>();
  const devices = useDisclosure<string>();

  const act = async (user: UserDetail, action: 'suspend' | 'reactivate', reason?: string) => {
    try {
      await change({ id: user.id, action, reason }).unwrap();
      toast.success(action === 'suspend' ? `${user.name} suspended` : `${user.name} reactivated`);
      suspendDialog.close();
    } catch (e) {
      toast.error('Action failed', toAppError(e).message);
    }
  };

  const menuFor = (u: UserDetail): MenuItem[] => [
    ...(u.role === 'STUDENT' ? [{ label: 'Device history', icon: HiOutlineDevicePhoneMobile, onSelect: () => devices.open(u.id) }] : []),
    ...(u.role !== 'ADMIN' && (u.status === 'ACTIVE' || u.status === 'PENDING_APPROVAL')
      ? [{ label: 'Suspend', icon: HiOutlineNoSymbol, tone: 'danger' as const, onSelect: () => suspendDialog.open(u) }]
      : []),
    ...(u.role !== 'ADMIN' && (u.status === 'SUSPENDED' || u.status === 'REJECTED')
      ? [{ label: 'Reactivate', icon: HiOutlineArrowPath, onSelect: () => void act(u, 'reactivate') }]
      : []),
  ];

  const columns: Column<UserDetail>[] = [
    { key: 'user', header: 'User', cell: (u) => <UserCell name={u.name} email={u.email} avatarUrl={u.avatar_url} /> },
    { key: 'role', header: 'Role', cell: (u) => (u.role ? <RoleBadge role={u.role} /> : <Text tone="subtle" size="xs">Not chosen</Text>) },
    { key: 'status', header: 'Status', cell: (u) => <UserStatusBadge status={u.status} /> },
    { key: 'devices', header: 'Devices', align: 'center', hideOnMobile: true, cell: (u) => (u.role === 'STUDENT' ? <Text mono>{u.devices_used}</Text> : '—') },
    { key: 'login', header: 'Last sign-in', hideOnMobile: true, cell: (u) => <Text tone="muted" size="xs">{u.last_login_at ? formatRelative(u.last_login_at) : 'Never'}</Text> },
    {
      key: 'menu',
      header: '',
      align: 'right',
      cell: (u) => {
        const items = menuFor(u);
        return items.length ? (
          <Menu items={items} trigger={({ toggle }) => <IconButton icon={HiOutlineEllipsisVertical} label={`Actions for ${u.name}`} size="sm" onClick={toggle} />} />
        ) : null;
      },
    },
  ];

  return (
    <>
      <PageHeader title="Users" description="Everyone who has signed in with an institute account." />
      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_auto_auto]">
        <SearchInput value={filters.q} onChange={(v) => setFilter('q', v)} placeholder="Search name or email" />
        <Select
          aria-label="Role"
          placeholder="All roles"
          value={filters.role}
          onValueChange={(v) => setFilter('role', v)}
          options={ROLES.map((r) => ({ value: r, label: titleCase(r) }))}
        />
        <Select
          aria-label="Status"
          placeholder="All statuses"
          value={filters.status}
          onValueChange={(v) => setFilter('status', v)}
          options={USER_STATUSES.map((s) => ({ value: s, label: titleCase(s) }))}
        />
      </div>
      <Card padding="none">
        <DataTable caption="Users" columns={columns} rows={data?.items} rowKey={(u) => u.id} loading={isFetching && !data} empty={{ title: 'No users match these filters' }} />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
      <ConfirmDialog
        open={suspendDialog.isOpen}
        onClose={suspendDialog.close}
        onConfirm={async (reason) => {
          if (suspendDialog.payload) await act(suspendDialog.payload, 'suspend', reason);
        }}
        loading={saving}
        title={`Suspend ${suspendDialog.payload?.name}?`}
        description="They are signed out everywhere and cannot use the system until reactivated."
        confirmLabel="Suspend"
        variant="danger"
        reason={{ label: 'Reason', required: true }}
      />
      <DeviceHistoryModal studentId={devices.isOpen ? devices.payload : null} onClose={devices.close} />
    </>
  );
}
