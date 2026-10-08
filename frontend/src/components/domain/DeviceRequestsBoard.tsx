import { HiOutlineCheck, HiOutlineClock, HiOutlineDevicePhoneMobile, HiOutlineXMark } from 'react-icons/hi2';

import { DeviceHistoryModal } from '@/components/domain/DeviceHistoryModal';
import { DeviceRequestStatusBadge } from '@/components/domain/StatusBadges';
import { UserCell } from '@/components/domain/UserCell';
import { Button, Card, ConfirmDialog, DataTable, Pagination, Tabs, Text, useToast, type Column } from '@/components/ui';
import { useAppDispatch, useAppSelector } from '@/app/hooks';
import { historyClosed, historyOpened, selectReviewingStudent } from '@/features/devices/deviceSlice';
import { useDisclosure } from '@/hooks/useDisclosure';
import { usePaginatedFilters } from '@/hooks/usePaginatedFilters';
import {
  useApproveDeviceRequestMutation,
  useDeviceRequestsQuery,
  useRejectDeviceRequestMutation,
} from '@/services/api/endpoints/devices';
import type { DeviceRequestWithStudent } from '@/types/api';
import type { DeviceRequestStatus } from '@/types/domain';
import { toAppError } from '@/utils/errors';
import { formatRelative } from '@/utils/format';

const TABS = [
  { value: 'PENDING', label: 'Pending' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
] as const;

type Decision = { request: DeviceRequestWithStudent; action: 'approve' | 'reject' };

/** Shared by professors and admins: review device-change requests with full device history. */
export function DeviceRequestsBoard() {
  const toast = useToast();
  const dispatch = useAppDispatch();
  const reviewing = useAppSelector(selectReviewingStudent);
  const { filters, setFilter, page, setPage, query } = usePaginatedFilters<{ status: DeviceRequestStatus }>({ status: 'PENDING' });
  const { data, isFetching } = useDeviceRequestsQuery(query);
  const [approve, approving] = useApproveDeviceRequestMutation();
  const [reject, rejecting] = useRejectDeviceRequestMutation();
  const decision = useDisclosure<Decision>();

  const decide = async (note: string) => {
    if (!decision.payload) return;
    const { request, action } = decision.payload;
    try {
      await (action === 'approve' ? approve : reject)({ id: request.id, note: note || undefined }).unwrap();
      toast.success(
        action === 'approve' ? 'Request approved' : 'Request rejected',
        action === 'approve' ? 'Old device revoked; the student can register a new one for 24 hours.' : undefined,
      );
      decision.close();
    } catch (e) {
      toast.error('Action failed', toAppError(e).message);
    }
  };

  const columns: Column<DeviceRequestWithStudent>[] = [
    { key: 'student', header: 'Student', cell: (r) => <UserCell name={r.student.name} email={r.student.email} avatarUrl={r.student.avatar_url} /> },
    {
      key: 'reason',
      header: 'Reason',
      cell: (r) => (
        <div className="max-w-xs">
          <Text className="line-clamp-2">{r.reason}</Text>
          <Text tone="subtle" size="xs" className="mt-0.5 flex items-center gap-1">
            <HiOutlineClock aria-hidden /> {formatRelative(r.created_at)}
          </Text>
        </div>
      ),
    },
    {
      key: 'devices',
      header: 'Devices used',
      align: 'center',
      hideOnMobile: true,
      cell: (r) => (
        <Button size="sm" variant="ghost" icon={HiOutlineDevicePhoneMobile} onClick={() => dispatch(historyOpened(r.student_id))}>
          {r.devices_used}
        </Button>
      ),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      cell: (r) =>
        r.status === 'PENDING' ? (
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="danger-soft" icon={HiOutlineXMark} onClick={() => decision.open({ request: r, action: 'reject' })}>
              Reject
            </Button>
            <Button size="sm" icon={HiOutlineCheck} onClick={() => decision.open({ request: r, action: 'approve' })}>
              Approve
            </Button>
          </div>
        ) : (
          <DeviceRequestStatusBadge status={r.status} />
        ),
    },
  ];

  const isApproval = decision.payload?.action === 'approve';
  return (
    <>
      <Tabs label="Request status" items={TABS} value={filters.status} onChange={(v) => setFilter('status', v)} className="mb-4" />
      <Card padding="none">
        <DataTable
          caption="Device change requests"
          columns={columns}
          rows={data?.items}
          rowKey={(r) => r.id}
          loading={isFetching && !data}
          empty={{ icon: HiOutlineDevicePhoneMobile, title: `No ${filters.status.toLowerCase()} requests addressed to you` }}
        />
        {data && <Pagination page={page} pages={data.pages} total={data.total} onPageChange={setPage} />}
      </Card>
      <ConfirmDialog
        open={decision.isOpen}
        onClose={decision.close}
        onConfirm={decide}
        loading={approving.isLoading || rejecting.isLoading}
        title={isApproval ? 'Approve device change?' : 'Reject device change?'}
        description={
          isApproval
            ? `${decision.payload?.request.student.name}'s current device will be revoked and a 24-hour registration window opened.`
            : 'The student keeps their current device.'
        }
        confirmLabel={isApproval ? 'Approve & revoke' : 'Reject'}
        variant={isApproval ? 'primary' : 'danger'}
        reason={{ label: 'Note (optional)', placeholder: 'Visible in the audit log' }}
      />
      <DeviceHistoryModal studentId={reviewing} onClose={() => dispatch(historyClosed())} />
    </>
  );
}
