import { api, cleanParams } from '@/services/api/baseApi';
import type { AdminStats, AuditEvent, Page, PageQuery, UserDetail } from '@/types/api';
import type { Role, UserStatus } from '@/types/domain';

export interface UserQuery extends PageQuery {
  role?: Role;
  status?: UserStatus;
  q?: string;
}

export interface AuditQuery extends PageQuery {
  event_type?: string;
  actor_id?: string;
  session_id?: string;
  since?: string;
  until?: string;
}

type StatusAction = 'approve' | 'reject' | 'suspend' | 'reactivate';

export const adminApi = api.injectEndpoints({
  endpoints: (build) => ({
    users: build.query<Page<UserDetail>, UserQuery>({
      query: (params) => ({ url: '/admin/users', params: cleanParams(params) }),
      providesTags: ['User'],
    }),
    changeUserStatus: build.mutation<UserDetail, { id: string; action: StatusAction; reason?: string }>({
      query: ({ id, action, reason }) => ({
        url: `/admin/users/${id}/${action}`,
        method: 'POST',
        body: action === 'approve' || action === 'reactivate' ? undefined : { reason },
      }),
      invalidatesTags: ['User', 'Stats'],
    }),
    adminStats: build.query<AdminStats, void>({ query: () => '/admin/stats', providesTags: ['Stats'] }),
    auditLog: build.query<Page<AuditEvent>, AuditQuery>({
      query: (params) => ({ url: '/admin/audit', params: cleanParams(params) }),
      providesTags: ['Audit'],
    }),
  }),
});

export const { useUsersQuery, useChangeUserStatusMutation, useAdminStatsQuery, useAuditLogQuery } = adminApi;
