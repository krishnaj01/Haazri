import { apiClient } from '@/core';
import type {
  AttendanceStatus,
  CourseSummary,
  MyAttendance,
  Page,
  QRPhase,
  ScanOptionsResponse,
  ScanVerifyResponse,
  SessionRoster,
} from '@/types';

export const attendanceApi = {
  scanOptions: (qr_token: string, scanned_at: number) =>
    apiClient.post<ScanOptionsResponse>('/attendance/scan/options', { qr_token, scanned_at }),
  scanVerify: (body: { session_id: string; phase: QRPhase; assertion: unknown; device_info?: Record<string, string> }) =>
    apiClient.post<ScanVerifyResponse>('/attendance/scan/verify', body),
  mine: (params: { offering_id?: string; status?: AttendanceStatus; page?: number; size?: number }) =>
    apiClient.get<Page<MyAttendance>>('/attendance/me', { params }),
  summary: () => apiClient.get<CourseSummary[]>('/attendance/me/summary'),
  roster: (sessionId: string) => apiClient.get<SessionRoster>(`/attendance/sessions/${sessionId}`),
  exportCsv: (sessionId: string) => apiClient.download(`/attendance/sessions/${sessionId}/export.csv`, 'attendance.csv'),
};
