import { HiOutlineCheck, HiOutlineUserPlus, HiOutlineXMark } from 'react-icons/hi2';

import { UserCell } from '@/components/domain/UserCell';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button, Card, ConfirmDialog, EmptyState, Skeleton, Text, useToast } from '@/components/ui';
import { useDisclosure } from '@/hooks/useDisclosure';
import { useChangeUserStatusMutation, useUsersQuery } from '@/services/api/endpoints/admin';
import type { UserDetail } from '@/types/api';
import { toAppError } from '@/utils/errors';
import { formatRelative } from '@/utils/format';

type Decision = { user: UserDetail; action: 'approve' | 'reject' };

export default function ApprovalsPage() {
  const toast = useToast();
  const { data, isLoading } = useUsersQuery({ role: 'PROFESSOR', status: 'PENDING_APPROVAL', size: 100 });
  const [change, { isLoading: saving }] = useChangeUserStatusMutation();
  const decision = useDisclosure<Decision>();

  const decide = async (reason: string) => {
    if (!decision.payload) return;
    const { user, action } = decision.payload;
    try {
      await change({ id: user.id, action, reason: reason || undefined }).unwrap();
      toast.success(action === 'approve' ? `${user.name} approved` : `${user.name} rejected`);
      decision.close();
    } catch (e) {
      toast.error('Action failed', toAppError(e).message);
    }
  };

  const approving = decision.payload?.action === 'approve';
  return (
    <>
      <PageHeader title="Professor approvals" description="Verify that each requester is faculty before granting professor access." />
      {isLoading ? (
        <Skeleton className="h-40" />
      ) : !data?.items.length ? (
        <Card>
          <EmptyState icon={HiOutlineUserPlus} title="All caught up" description="No professor accounts are waiting for approval." />
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.items.map((u) => (
            <Card key={u.id} className="flex flex-col gap-4">
              <UserCell name={u.name} email={u.email} avatarUrl={u.avatar_url} />
              <Text tone="muted" size="xs">
                Requested {formatRelative(u.created_at)}
              </Text>
              <div className="flex gap-2">
                <Button icon={HiOutlineCheck} onClick={() => decision.open({ user: u, action: 'approve' })}>
                  Approve
                </Button>
                <Button variant="danger-soft" icon={HiOutlineXMark} onClick={() => decision.open({ user: u, action: 'reject' })}>
                  Reject
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
      <ConfirmDialog
        open={decision.isOpen}
        onClose={decision.close}
        onConfirm={decide}
        loading={saving}
        title={approving ? `Approve ${decision.payload?.user.name}?` : `Reject ${decision.payload?.user.name}?`}
        description={approving ? 'They will be able to run lectures for courses assigned to them.' : 'They will see your reason and lose access.'}
        confirmLabel={approving ? 'Approve' : 'Reject'}
        variant={approving ? 'primary' : 'danger'}
        reason={approving ? undefined : { label: 'Reason', required: true, placeholder: 'e.g. Not a faculty member' }}
      />
    </>
  );
}
