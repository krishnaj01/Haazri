import { useEffect } from 'react';
import { HiOutlineClock } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { AuthLayout } from '@/components/layout/AuthLayout';
import { Button, Stack, Text } from '@/components/ui';
import { POLL } from '@/config/constants';
import { homePathFor, useAuth } from '@/features/auth/useAuth';
import { useLogoutMutation, useMeQuery, useRefreshMutation } from '@/services/api/endpoints/auth';

export default function PendingApprovalPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data: me } = useMeQuery(undefined, { pollingInterval: POLL.pendingApprovalMs });
  const [refresh] = useRefreshMutation();
  const [logout, { isLoading: leaving }] = useLogoutMutation();

  // Once approved, get a fresh token (its status claim changes) and go to the dashboard.
  useEffect(() => {
    if (me && me.status !== 'PENDING_APPROVAL') {
      void refresh().then(() => navigate(homePathFor(me), { replace: true }));
    }
  }, [me, refresh, navigate]);

  return (
    <AuthLayout title="Awaiting approval" description="An administrator needs to verify your professor account.">
      <Stack gap="lg" align="center" className="text-center">
        <span className="flex size-16 items-center justify-center rounded-pill bg-warning-soft text-warning">
          <HiOutlineClock aria-hidden className="size-8" />
        </span>
        <Text tone="muted">
          Signed in as <span className="font-medium text-fg">{user?.email}</span>. This page updates automatically once you&apos;re
          approved.
        </Text>
        <Button variant="ghost" loading={leaving} onClick={() => void logout().then(() => navigate('/login'))}>
          Sign out
        </Button>
      </Stack>
    </AuthLayout>
  );
}
