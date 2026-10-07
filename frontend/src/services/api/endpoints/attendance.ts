import { api, cleanParams } from '@/services/api/baseApi';
import type {
  CourseSummary,
  MyAttendance,
  Page,
  PageQuery,
  ScanOptionsResponse,
  ScanVerifyResponse,
  SessionRoster,
} from '@/types/api';
import type { AttendanceStatus, QRPhase } from '@/types/domain';

export interface MyAttendanceQuery extends PageQuery {
  course_id?: string;
  status?: AttendanceStatus;
}

export const attendanceApi = api.injectEndpoints({
  endpoints: (build) => ({
    scanOptions: build.mutation<ScanOptionsResponse, { qr_token: string; scanned_at: number }>({
      query: (body) => ({ url: '/attendance/scan/options', method: 'POST', body }),
    }),
    scanVerify: build.mutation<
      ScanVerifyResponse,
      { session_id: string; phase: QRPhase; assertion: unknown; device_info?: Record<string, string> }
    >({
      query: (body) => ({ url: '/attendance/scan/verify', method: 'POST', body }),
      invalidatesTags: ['Attendance'],
    }),
    myAttendance: build.query<Page<MyAttendance>, MyAttendanceQuery>({
      query: (params) => ({ url: '/attendance/me', params: cleanParams(params) }),
      providesTags: ['Attendance'],
    }),
    mySummary: build.query<CourseSummary[], void>({ query: () => '/attendance/me/summary', providesTags: ['Attendance'] }),
    sessionRoster: build.query<SessionRoster, string>({
      query: (id) => `/attendance/sessions/${id}`,
      providesTags: (_r, _e, id) => [{ type: 'Roster', id }],
    }),
  }),
});

export const {
  useScanOptionsMutation,
  useScanVerifyMutation,
  useMyAttendanceQuery,
  useMySummaryQuery,
  useSessionRosterQuery,
} = attendanceApi;
