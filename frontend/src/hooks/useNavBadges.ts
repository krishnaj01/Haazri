import { useAdminStatsQuery } from '@/services/api/endpoints/admin';
import { useDeviceRequestsQuery } from '@/services/api/endpoints/devices';
import type { Role } from '@/types/domain';

/** Pending-work counters shown next to sidebar items. */
export function useNavBadges(role: Role | null) {
  const isAdmin = role === 'ADMIN';
  const canReview = role === 'ADMIN' || role === 'PROFESSOR';
  const { data: stats } = useAdminStatsQuery(undefined, { skip: !isAdmin, pollingInterval: 60_000 });
  const { data: requests } = useDeviceRequestsQuery(
    { status: 'PENDING', size: 1 },
    { skip: !canReview || isAdmin, pollingInterval: 60_000 },
  );
  return {
    pendingProfessors: stats?.pending_professors,
    pendingDeviceRequests: isAdmin ? stats?.pending_device_requests : requests?.total,
  };
}
