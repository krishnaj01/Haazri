import { api, cleanParams } from '@/services/api/baseApi';
import type { LectureSession, Page, PageQuery, QRCode } from '@/types/api';
import type { SessionStatus } from '@/types/domain';

export interface SessionQuery extends PageQuery {
  status?: SessionStatus[];
  course_id?: string;
}

type Transition = 'start' | 'end' | 'close';

export const sessionsApi = api.injectEndpoints({
  endpoints: (build) => ({
    sessions: build.query<Page<LectureSession>, SessionQuery>({
      query: ({ status, ...rest }) => {
        const params = new URLSearchParams(Object.entries(cleanParams(rest)).map(([k, v]) => [k, String(v)]));
        status?.forEach((s) => params.append('status', s));
        return `/sessions?${params.toString()}`;
      },
      providesTags: ['Session'],
    }),
    liveSessions: build.query<Page<LectureSession>, PageQuery | void>({
      query: (params) => ({ url: '/sessions/live', params: cleanParams(params ?? {}) }),
      providesTags: ['Session'],
    }),
    session: build.query<LectureSession, string>({
      query: (id) => `/sessions/${id}`,
      providesTags: (_r, _e, id) => [{ type: 'Session', id }],
    }),
    createSession: build.mutation<LectureSession, { course_id: string; room?: string }>({
      query: (body) => ({ url: '/sessions', method: 'POST', body }),
      invalidatesTags: ['Session'],
    }),
    transitionSession: build.mutation<
      LectureSession,
      { id: string; action: Transition; final_window_seconds?: number }
    >({
      query: ({ id, action, final_window_seconds }) => ({
        url: `/sessions/${id}/${action}`,
        method: 'POST',
        body: action === 'end' ? { final_window_seconds } : undefined,
      }),
      invalidatesTags: (_r, _e, { id }) => ['Session', { type: 'Session', id }, { type: 'Roster', id }],
    }),
    currentQR: build.query<QRCode, string>({ query: (id) => `/sessions/${id}/qr`, keepUnusedDataFor: 0 }),
    wsTicket: build.mutation<{ ticket: string; expires_in: number }, string>({
      query: (id) => ({ url: `/sessions/${id}/ws-ticket`, method: 'POST' }),
    }),
  }),
});

export const {
  useSessionsQuery,
  useLiveSessionsQuery,
  useSessionQuery,
  useCreateSessionMutation,
  useTransitionSessionMutation,
  useLazyCurrentQRQuery,
  useWsTicketMutation,
} = sessionsApi;
