import { adminApi, devicesApi } from '@/api';
import { useApiQuery } from '@/hooks/useApiQuery';
import type { Role } from '@/types';

/** Pending-work counters shown next to sidebar items. */
export function useNavBadges(role: Role | null) {
  const isAdmin = role === 'ADMIN';
  const { data: stats } = useApiQuery('nav:stats', adminApi.stats, { enabled: isAdmin, tags: ['stats'], pollMs: 60_000 });
  // Device requests are addressed to one reviewer, so admins count only their own queue too.
  const { data: requests } = useApiQuery(
    'nav:device-requests',
    () => devicesApi.requests({ status: 'PENDING', size: 1 }),
    { enabled: isAdmin || role === 'PROFESSOR', tags: ['deviceRequests'], pollMs: 60_000 },
  );
  return {
    pendingProfessors: stats?.pending_professors,
    pendingDeviceRequests: requests?.total,
  };
}
