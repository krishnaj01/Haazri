import { useState } from 'react';

import { adminApi } from '@/api';
import { PageHeader, ReasonModal, UserCell } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { term, termLc } from '@/config/institution';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { UserDetail } from '@/types';
import { formatRelative, getIconComponent, toAppError } from '@/utils';

type Decision = { user: UserDetail; action: 'approve' | 'reject' };

export default function ApprovalsPage() {
  const { addToast } = useToastStore();
  const { data, loading } = useApiQuery('users:pending-professors', () => adminApi.users({ role: 'PROFESSOR', status: 'PENDING_APPROVAL', size: 100 }), {
    tags: ['users'],
  });
  const [change, saving] = useApiMutation(adminApi.changeStatus, ['users', 'stats']);
  const [decision, setDecision] = useState<Decision | null>(null);
  const approving = decision?.action === 'approve';

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title={`${term('professor')} approvals`} description={`Verify that each requester is faculty before granting ${termLc('professor')} access.`} />
      {loading ? (
        <div className="skeleton h-40 w-full" />
      ) : !data?.items.length ? (
        <div className="flex flex-col items-center gap-2 py-16 text-center">
          {getIconComponent('UserCheck', 40, 'text-success')}
          <Typography variant="h5" className="font-semibold">
            All caught up
          </Typography>
          <Typography variant="body2" className="text-base-content/70">
            No professor accounts are waiting for approval.
          </Typography>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {data.items.map((u) => (
            <Card key={u.id} bordered className="shadow-sm">
              <CardBody>
                <UserCell name={u.name} email={u.email} avatarUrl={u.avatar_url} />
                <Typography variant="caption" className="text-base-content/70">
                  Requested {formatRelative(u.created_at)}
                </Typography>
                <div className="card-actions mt-2">
                  <Button size="sm" icon={getIconComponent('Check', 14)} onClick={() => setDecision({ user: u, action: 'approve' })}>
                    Approve
                  </Button>
                  <Button size="sm" variant="error" soft icon={getIconComponent('X', 14)} onClick={() => setDecision({ user: u, action: 'reject' })}>
                    Reject
                  </Button>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
      <ReasonModal
        isOpen={Boolean(decision)}
        onClose={() => setDecision(null)}
        loading={saving}
        title={approving ? `Approve ${decision?.user.name}?` : `Reject ${decision?.user.name}?`}
        message={approving ? 'They will be able to run lectures for courses assigned to them.' : 'They will see your reason and lose access.'}
        confirmText={approving ? 'Approve' : 'Reject'}
        variant={approving ? 'primary' : 'error'}
        reason={approving ? undefined : { label: 'Reason', required: true, placeholder: 'e.g. Not a faculty member' }}
        onConfirm={async (reason) => {
          if (!decision) return;
          try {
            await change(decision.user.id, decision.action, reason || undefined);
            addToast({ message: `${decision.user.name} ${approving ? 'approved' : 'rejected'}`, variant: 'success' });
            setDecision(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </div>
  );
}
