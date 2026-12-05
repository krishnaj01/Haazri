import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

import { authApi } from '@/api';
import { AuthShell } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { POLL } from '@/config/env';
import { termLc } from '@/config/institution';
import { homePathFor } from '@/config/navigation';
import { useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore } from '@/store';
import { getIconComponent } from '@/utils';

export default function PendingApprovalPage() {
  const { user, logout, refreshSession } = useAuthStore();
  const navigate = useNavigate();
  const { data: me } = useApiQuery('me:pending', authApi.me, { pollMs: POLL.pendingApprovalMs });

  // Once approved, get a fresh token (its status claim changes) and go to the dashboard.
  useEffect(() => {
    if (me && me.status !== 'PENDING_APPROVAL') {
      void refreshSession().then(() => navigate(homePathFor(me), { replace: true }));
    }
  }, [me, refreshSession, navigate]);

  return (
    <AuthShell title="Awaiting approval" subtitle={`An administrator needs to verify your ${termLc('professor')} account.`}>
      <div className="flex flex-col items-center gap-5 text-center">
        <span className="flex size-16 items-center justify-center rounded-full bg-warning/15 text-warning">{getIconComponent('Clock', 32)}</span>
        <Typography variant="body2" className="text-base-content/70">
          Signed in as <span className="font-medium text-base-content">{user?.email}</span>. This page updates automatically once you&apos;re
          approved.
        </Typography>
        <Button variant="ghost" onClick={() => void logout().then(() => navigate('/login'))}>
          Sign out
        </Button>
      </div>
    </AuthShell>
  );
}
