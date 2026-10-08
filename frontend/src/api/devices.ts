import { apiClient } from '@/core';
import type {
  Credential,
  DeviceHistory,
  DeviceRequest,
  DeviceRequestStatus,
  DeviceRequestWithStudent,
  MyDeviceRequest,
  MyDevices,
  Page,
  PublicKeyCredentialCreationOptionsJSON,
  RegistrationWindow,
  Reviewer,
} from '@/types';

export const devicesApi = {
  mine: () => apiClient.get<MyDevices>('/devices/me'),
  registrationOptions: () => apiClient.post<PublicKeyCredentialCreationOptionsJSON>('/webauthn/register/options'),
  registrationVerify: (credential: unknown, device_label?: string) =>
    apiClient.post<Credential>('/webauthn/register/verify', { credential, device_label }),
  reviewers: () => apiClient.get<Reviewer[]>('/devices/reviewers'),
  requestChange: (reason: string, reviewer_id: string) =>
    apiClient.post<MyDeviceRequest>('/devices/change-request', { reason, reviewer_id }),
  requests: (params: { status?: DeviceRequestStatus; page?: number; size?: number }) =>
    apiClient.get<Page<DeviceRequestWithStudent>>('/devices/change-requests', { params }),
  approve: (id: string, note?: string) => apiClient.post<DeviceRequest>(`/devices/change-requests/${id}/approve`, { note }),
  reject: (id: string, note?: string) => apiClient.post<DeviceRequest>(`/devices/change-requests/${id}/reject`, { note }),
  history: (studentId: string) => apiClient.get<DeviceHistory>(`/devices/students/${studentId}/history`),
  revoke: (credentialId: string, reason: string) => apiClient.post(`/devices/${credentialId}/revoke`, { reason }),
  openWindow: (student_id: string, reason?: string) =>
    apiClient.post<RegistrationWindow>('/devices/register-window', { student_id, reason }),
};
