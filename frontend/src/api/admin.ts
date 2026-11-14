import { apiClient } from '@/core';
import type { AdminStats, AuditEvent, AuditSummary, Page, Role, UserDetail, UserStatus } from '@/types';

export interface UserQuery {
  role?: Role;
  status?: UserStatus;
  q?: string;
  page?: number;
  size?: number;
}

export interface AuditQuery {
  event_type?: string;
  since?: string;
  until?: string;
  session_id?: string;
  page?: number;
  size?: number;
}

export type UserStatusAction = 'approve' | 'reject' | 'suspend' | 'reactivate';

export const adminApi = {
  users: (params: UserQuery) => apiClient.get<Page<UserDetail>>('/admin/users', { params }),
  changeStatus: (id: string, action: UserStatusAction, reason?: string) =>
    apiClient.post<UserDetail>(`/admin/users/${id}/${action}`, action === 'approve' || action === 'reactivate' ? undefined : { reason }),
  stats: () => apiClient.get<AdminStats>('/admin/stats'),
  audit: (params: AuditQuery) => apiClient.get<Page<AuditEvent>>('/admin/audit', { params }),
  auditSummary: (days = 30) => apiClient.get<AuditSummary>('/admin/audit/summary', { params: { days } }),
};
