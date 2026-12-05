import React, { useState } from 'react';

import { DeviceHistoryModal } from '@/components/attendance/DeviceComponents';
import { ReasonModal } from '@/components/attendance/ReasonModal';
import { DeviceRequestStatusBadge } from '@/components/attendance/StatusBadges';
import { pageProps } from '@/components/attendance/Tables';
import { UserCell } from '@/components/attendance/UserCell';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { devicesApi } from '@/api';
import { term, termLc } from '@/config/institution';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { DeviceRequestStatus, DeviceRequestWithStudent } from '@/types';
import { formatRelative, getIconComponent, toAppError } from '@/utils';

const TABS: { value: DeviceRequestStatus; label: string }[] = [
  { value: 'PENDING', label: 'Pending' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
];

type Decision = { request: DeviceRequestWithStudent; action: 'approve' | 'reject' };

/** The device-change requests addressed to the signed-in professor or admin, with each student's device history. */
export const DeviceRequestsBoard: React.FC = () => {
  const { addToast } = useToastStore();
  const [status, setStatus] = useState<DeviceRequestStatus>('PENDING');
  const [page, setPage] = useState(1);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [historyFor, setHistoryFor] = useState<string | null>(null);
  const { data, loading } = useApiQuery(`device-requests:${status}:${page}`, () => devicesApi.requests({ status, page, size: 20 }), {
    tags: ['deviceRequests'],
  });
  const [approve, approving] = useApiMutation(devicesApi.approve, ['deviceRequests', 'devices', 'stats']);
  const [reject, rejecting] = useApiMutation(devicesApi.reject, ['deviceRequests', 'stats']);

  const columns: ColumnConfig<DeviceRequestWithStudent>[] = [
    {
      key: 'student',
      header: term('student'),
      customRender: (_v, r) => (
        <div>
          <UserCell name={r.student.name} email={r.student.email} avatarUrl={r.student.avatar_url} />
          <Typography variant="caption" className="mt-1 line-clamp-2 max-w-[11rem] text-base-content/70 sm:hidden">
            {r.reason}
          </Typography>
        </div>
      ),
    },
    {
      key: 'reason',
      header: 'Reason',
      className: 'hidden sm:table-cell',
      customRender: (_v, r) => (
        <div className="max-w-xs">
          <Typography variant="body2" className="line-clamp-2">
            {r.reason}
          </Typography>
          <Typography variant="caption" className="flex items-center gap-1 text-base-content/65">
            {getIconComponent('Clock', 12)} {formatRelative(r.created_at)}
          </Typography>
        </div>
      ),
    },
    {
      key: 'devices_used',
      header: 'Devices used',
      align: 'center',
      className: 'hidden md:table-cell',
      customRender: (_v, r) => (
        <Button size="sm" variant="ghost" icon={getIconComponent('Smartphone', 16)} onClick={() => setHistoryFor(r.student_id)}>
          {r.devices_used}
        </Button>
      ),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      customRender: (_v, r) =>
        r.status === 'PENDING' ? (
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="error" soft aria-label="Reject" icon={getIconComponent('X', 14)} onClick={() => setDecision({ request: r, action: 'reject' })}>
              <span className="hidden sm:inline">Reject</span>
            </Button>
            <Button size="sm" aria-label="Approve" icon={getIconComponent('Check', 14)} onClick={() => setDecision({ request: r, action: 'approve' })}>
              <span className="hidden sm:inline">Approve</span>
            </Button>
          </div>
        ) : (
          <DeviceRequestStatusBadge status={r.status} />
        ),
    },
  ];

  const isApproval = decision?.action === 'approve';
  return (
    <>
      <div role="tablist" className="tabs tabs-box mb-4 w-fit">
        {TABS.map((t) => (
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
      <InfinityTable
        data={(data?.items ?? []) as DeviceRequestWithStudent[] & Record<string, unknown>[]}
        columns={columns}
        loading={loading}
        pagination={pageProps(data, setPage)}
        emptyTitle={`No ${status.toLowerCase()} requests addressed to you`}
      />
      <ReasonModal
        isOpen={Boolean(decision)}
        onClose={() => setDecision(null)}
        loading={approving || rejecting}
        title={isApproval ? 'Approve device change?' : 'Reject device change?'}
        message={
          isApproval
            ? `${decision?.request.student.name}'s current device will be revoked and a 24-hour registration window opened.`
            : `The ${termLc('student')} keeps their current device.`
        }
        confirmText={isApproval ? 'Approve & revoke' : 'Reject'}
        variant={isApproval ? 'primary' : 'error'}
        reason={{ label: 'Note (optional)', placeholder: 'Visible in the audit log' }}
        onConfirm={async (note) => {
          if (!decision) return;
          try {
            await (isApproval ? approve : reject)(decision.request.id, note || undefined);
            addToast({ message: isApproval ? 'Request approved — old device revoked.' : 'Request rejected', variant: 'success' });
            setDecision(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
      <DeviceHistoryModal studentId={historyFor} onClose={() => setHistoryFor(null)} />
    </>
  );
};
