import { apiClient } from '@/core';
import type {
  AttendanceStatus,
  CourseSummary,
  MyAttendance,
  CourseStanding,
  ManualMarkResponse,
  MyStats,
  OfferingStats,
  Page,
  QRPhase,
  ScanOptionsResponse,
  ScanVerifyResponse,
  SessionRoster,
  StatsOverview,
  StudentReport,
} from '@/types';

export const attendanceApi = {
  scanOptions: (qr_token: string, scanned_at: number) =>
    apiClient.post<ScanOptionsResponse>('/attendance/scan/options', { qr_token, scanned_at }),
  scanVerify: (body: { session_id: string; phase: QRPhase; assertion: unknown; device_info?: Record<string, string> }) =>
    apiClient.post<ScanVerifyResponse>('/attendance/scan/verify', body),
  mine: (params: { offering_id?: string; status?: AttendanceStatus; page?: number; size?: number }) =>
    apiClient.get<Page<MyAttendance>>('/attendance/me', { params }),
  summary: () => apiClient.get<CourseSummary[]>('/attendance/me/summary'),
  myStats: (weeks = 12) => apiClient.get<MyStats>('/attendance/me/stats', { params: { weeks } }),
  overview: (days = 90) => apiClient.get<StatsOverview>('/attendance/stats/overview', { params: { days } }),
  offeringStats: (offeringId: string) => apiClient.get<OfferingStats>(`/attendance/stats/offerings/${offeringId}`),
  myCourse: (offeringId: string) => apiClient.get<CourseStanding>(`/attendance/me/offerings/${offeringId}`),
  studentReport: (studentId: string) => apiClient.get<StudentReport>(`/attendance/stats/students/${studentId}`),
  roster: (sessionId: string) => apiClient.get<SessionRoster>(`/attendance/sessions/${sessionId}`),
  /** Professor only: mark students present (CONFIRMED) by roll number, any lecture state. */
  markManual: (sessionId: string, roll_nos: string[]) =>
    apiClient.post<ManualMarkResponse>(`/attendance/sessions/${sessionId}/manual`, { roll_nos }),
  exportCsv: (sessionId: string) => apiClient.download(`/attendance/sessions/${sessionId}/export.csv`, 'attendance.csv'),
};
