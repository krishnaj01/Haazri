import { credentialsReceived, loggedOut, userUpdated } from '@/features/auth/authSlice';
import { api, refreshSession } from '@/services/api/baseApi';
import type { Me, TokenResponse } from '@/types/api';

export const authApi = api.injectEndpoints({
  endpoints: (build) => ({
    me: build.query<Me, void>({
      query: () => '/auth/me',
      providesTags: ['Me'],
      async onQueryStarted(_, { dispatch, queryFulfilled }) {
        const { data } = await queryFulfilled.catch(() => ({ data: null }));
        if (data) dispatch(userUpdated(data));
      },
    }),
    /** Goes through the shared single-flight refresh (see baseApi). */
    refresh: build.mutation<boolean, void>({
      queryFn: async (_arg, baseApi) => ({ data: await refreshSession(baseApi) }),
    }),
    register: build.mutation<TokenResponse, { role: 'STUDENT' | 'PROFESSOR' }>({
      query: (body) => ({ url: '/auth/register', method: 'POST', body }),
      invalidatesTags: ['Me'],
      async onQueryStarted(_, { dispatch, queryFulfilled }) {
        const { data } = await queryFulfilled.catch(() => ({ data: null }));
        if (data) dispatch(credentialsReceived(data));
      },
    }),
    logout: build.mutation<{ message: string }, void>({
      query: () => ({ url: '/auth/logout', method: 'POST' }),
      async onQueryStarted(_, { dispatch, queryFulfilled }) {
        await queryFulfilled.catch(() => undefined);
        dispatch(loggedOut());
        dispatch(api.util.resetApiState());
      },
    }),
  }),
});

export const { useMeQuery, useRefreshMutation, useRegisterMutation, useLogoutMutation } = authApi;
