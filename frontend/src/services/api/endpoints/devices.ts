import { api, cleanParams } from '@/services/api/baseApi';
import type {
  Credential,
  DeviceHistory,
  DeviceRequest,
  DeviceRequestWithStudent,
  MyDeviceRequest,
  MyDevices,
  Page,
  PageQuery,
  PublicKeyCredentialCreationOptionsJSON,
  RegistrationWindow,
  Reviewer,
} from '@/types/api';
import type { DeviceRequestStatus } from '@/types/domain';

export const devicesApi = api.injectEndpoints({
  endpoints: (build) => ({
    myDevices: build.query<MyDevices, void>({ query: () => '/devices/me', providesTags: ['Device'] }),
    registrationOptions: build.mutation<PublicKeyCredentialCreationOptionsJSON, void>({
      query: () => ({ url: '/webauthn/register/options', method: 'POST' }),
    }),
    registrationVerify: build.mutation<Credential, { credential: unknown; device_label?: string }>({
      query: (body) => ({ url: '/webauthn/register/verify', method: 'POST', body }),
      invalidatesTags: ['Device', 'Me'],
    }),
    deviceReviewers: build.query<Reviewer[], void>({ query: () => '/devices/reviewers' }),
    requestDeviceChange: build.mutation<MyDeviceRequest, { reason: string; reviewer_id: string }>({
      query: (body) => ({ url: '/devices/change-request', method: 'POST', body }),
      invalidatesTags: ['Device'],
    }),
    deviceRequests: build.query<Page<DeviceRequestWithStudent>, PageQuery & { status?: DeviceRequestStatus }>({
      query: (params) => ({ url: '/devices/change-requests', params: cleanParams(params) }),
      providesTags: ['DeviceRequest'],
    }),
    approveDeviceRequest: build.mutation<DeviceRequest, { id: string; note?: string }>({
      query: ({ id, note }) => ({ url: `/devices/change-requests/${id}/approve`, method: 'POST', body: { note } }),
      invalidatesTags: ['DeviceRequest', 'Device', 'Stats'],
    }),
    rejectDeviceRequest: build.mutation<DeviceRequest, { id: string; note?: string }>({
      query: ({ id, note }) => ({ url: `/devices/change-requests/${id}/reject`, method: 'POST', body: { note } }),
      invalidatesTags: ['DeviceRequest', 'Stats'],
    }),
    studentDeviceHistory: build.query<DeviceHistory, string>({
      query: (studentId) => `/devices/students/${studentId}/history`,
      providesTags: (_r, _e, id) => [{ type: 'Device', id }],
    }),
    revokeDevice: build.mutation<{ message: string }, { credentialId: string; reason: string; studentId: string }>({
      query: ({ credentialId, reason }) => ({
        url: `/devices/${credentialId}/revoke`,
        method: 'POST',
        body: { reason },
      }),
      invalidatesTags: (_r, _e, { studentId }) => [{ type: 'Device', id: studentId }, 'DeviceRequest'],
    }),
    openRegistrationWindow: build.mutation<RegistrationWindow, { student_id: string; hours?: number; reason?: string }>({
      query: (body) => ({ url: '/devices/register-window', method: 'POST', body }),
      invalidatesTags: (_r, _e, { student_id }) => [{ type: 'Device', id: student_id }],
    }),
  }),
});

export const {
  useMyDevicesQuery,
  useRegistrationOptionsMutation,
  useRegistrationVerifyMutation,
  useDeviceReviewersQuery,
  useRequestDeviceChangeMutation,
  useDeviceRequestsQuery,
  useApproveDeviceRequestMutation,
  useRejectDeviceRequestMutation,
  useStudentDeviceHistoryQuery,
  useRevokeDeviceMutation,
  useOpenRegistrationWindowMutation,
} = devicesApi;
