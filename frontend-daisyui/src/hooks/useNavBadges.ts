import { adminApi, devicesApi } from '@/api';
import { useApiQuery } from '@/hooks/useApiQuery';
import type { Role } from '@/types';

/** Pending-work counters shown next to sidebar items. */
export function useNavBadges(role: Role | null) {
  const isAdmin = role === 'ADMIN';
  const { data: stats } = useApiQuery('nav:stats', adminApi.stats, { enabled: isAdmin, tags: ['stats'], pollMs: 60_000 });
  const { data: requests } = useApiQuery(
    'nav:device-requests',
    () => devicesApi.requests({ status: 'PENDING', size: 1 }),
    { enabled: role === 'PROFESSOR', tags: ['deviceRequests'], pollMs: 60_000 },
  );
  return {
    pendingProfessors: stats?.pending_professors,
    pendingDeviceRequests: isAdmin ? stats?.pending_device_requests : requests?.total,
  };
}
