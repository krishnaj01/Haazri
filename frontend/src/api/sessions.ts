import { apiClient } from '@/core';
import type { LectureSession, Page, QRCode, SessionStatus } from '@/types';

export interface SessionQuery {
  status?: SessionStatus[];
  offering_id?: string;
  page?: number;
  size?: number;
}

export type SessionTransition = 'start' | 'end' | 'close' | 'reopen-check-in' | 'stop-check-in';

export const sessionsApi = {
  // `status` is a repeated query param (?status=A&status=B).
  list: ({ status, ...params }: SessionQuery) =>
    apiClient.get<Page<LectureSession>>('/sessions', { params: { ...params, status }, paramsSerializer: { indexes: null } }),
  live: (params: { page?: number; size?: number } = {}) => apiClient.get<Page<LectureSession>>('/sessions/live', { params }),
  get: (id: string) => apiClient.get<LectureSession>(`/sessions/${id}`),
  create: (offering_id: string, open_to_all = false) =>
    apiClient.post<LectureSession>('/sessions', { offering_id, open_to_all }),
  transition: (id: string, action: SessionTransition, final_window_seconds?: number) =>
    apiClient.post<LectureSession>(`/sessions/${id}/${action}`, action === 'end' ? { final_window_seconds } : undefined),
  qr: (id: string) => apiClient.get<QRCode>(`/sessions/${id}/qr`),
  wsTicket: (id: string) => apiClient.post<{ ticket: string; expires_in: number }>(`/sessions/${id}/ws-ticket`),
};
