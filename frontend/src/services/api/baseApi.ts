import {
  createApi,
  fetchBaseQuery,
  type BaseQueryFn,
  type FetchArgs,
  type FetchBaseQueryError,
} from '@reduxjs/toolkit/query/react';

import { env } from '@/config/env';
import { credentialsReceived, loggedOut } from '@/features/auth/authSlice';
import { TAGS } from '@/services/api/tags';
import type { ApiErrorBody, TokenResponse } from '@/types/api';

interface TokenState {
  auth: { accessToken: string | null };
}

const rawBaseQuery = fetchBaseQuery({
  baseUrl: env.apiBase,
  credentials: 'include', // refresh cookie
  prepareHeaders: (headers, { getState }) => {
    const token = (getState() as TokenState).auth.accessToken;
    if (token) headers.set('Authorization', `Bearer ${token}`);
    return headers;
  },
});

const REFRESHABLE = new Set(['token_expired', 'invalid_token', 'missing_token']);
let refreshing: Promise<boolean> | null = null;

/**
 * Refresh tokens rotate and a reused one revokes the whole session, so refreshes must never
 * overlap: single-flight within this tab, and serialised across tabs with the Web Locks API
 * (each tab then sends the latest cookie).
 */
function withCrossTabLock<T>(fn: () => Promise<T>): Promise<T> {
  return navigator.locks?.request ? navigator.locks.request('auth-refresh', fn) : fn();
}

export function refreshSession(api: Parameters<BaseQueryFn>[1]): Promise<boolean> {
  refreshing ??= withCrossTabLock(async () => {
    const result = await rawBaseQuery({ url: '/auth/refresh', method: 'POST' }, api, {});
    if (result.data) {
      api.dispatch(credentialsReceived(result.data as TokenResponse));
      return true;
    }
    api.dispatch(loggedOut());
    return false;
  }).finally(() => {
    refreshing = null;
  });
  return refreshing;
}

const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extraOptions,
) => {
  if (refreshing) await refreshing;
  let result = await rawBaseQuery(args, api, extraOptions);
  const url = typeof args === 'string' ? args : args.url;
  const code = (result.error?.data as ApiErrorBody | undefined)?.error?.code;
  if (result.error?.status === 401 && code && REFRESHABLE.has(code) && !url.startsWith('/auth/refresh')) {
    if (await refreshSession(api)) result = await rawBaseQuery(args, api, extraOptions);
  }
  return result;
};

export const api = createApi({
  reducerPath: 'api',
  baseQuery: baseQueryWithReauth,
  tagTypes: TAGS,
  refetchOnReconnect: true,
  endpoints: () => ({}),
});

/** Strip undefined/empty values so they don't end up as `?x=undefined`. */
export function cleanParams<T extends object>(params: T): Record<string, string | number | boolean> {
  return Object.fromEntries(
    Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''),
  ) as Record<string, string | number | boolean>;
}
