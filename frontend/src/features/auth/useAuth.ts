import { useEffect } from 'react';

import { useAppDispatch, useAppSelector } from '@/app/hooks';
import { bootstrapStarted, selectAuth } from '@/features/auth/authSlice';
import { useRefreshMutation } from '@/services/api/endpoints/auth';
import type { Me } from '@/types/api';

export function useAuth() {
  return useAppSelector(selectAuth);
}

// Module-level so StrictMode's double effect (and remounts) can never refresh twice.
let bootstrapped = false;

/** On first load, exchange the refresh cookie (if any) for an access token. */
export function useAuthBootstrap(): void {
  const dispatch = useAppDispatch();
  const [refresh] = useRefreshMutation();
  useEffect(() => {
    if (bootstrapped) return;
    bootstrapped = true;
    dispatch(bootstrapStarted());
    void refresh();
  }, [dispatch, refresh]);
}

/** Where a signed-in user belongs, based on onboarding/approval status and role. */
export function homePathFor(user: Me | null): string {
  if (!user) return '/login';
  switch (user.status) {
    case 'ONBOARDING':
      return '/onboarding';
    case 'PENDING_APPROVAL':
      return '/pending-approval';
    case 'REJECTED':
    case 'SUSPENDED':
      return '/account-status';
    default:
      break;
  }
  if (user.role === 'ADMIN') return '/admin';
  if (user.role === 'PROFESSOR') return '/professor';
  return user.has_active_device ? '/student' : '/student/device';
}
