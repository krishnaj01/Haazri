import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { Me, TokenResponse } from '@/types/api';

export type AuthStatus = 'idle' | 'loading' | 'authenticated' | 'anonymous';

interface AuthState {
  status: AuthStatus;
  /** Kept in memory only — never persisted. The refresh token is an httpOnly cookie. */
  accessToken: string | null;
  expiresAt: number | null;
  user: Me | null;
}

const initialState: AuthState = { status: 'idle', accessToken: null, expiresAt: null, user: null };

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    bootstrapStarted(state) {
      state.status = 'loading';
    },
    credentialsReceived(state, { payload }: PayloadAction<TokenResponse>) {
      state.status = 'authenticated';
      state.accessToken = payload.access_token;
      state.expiresAt = Date.now() + payload.expires_in * 1000;
      state.user = payload.user;
    },
    userUpdated(state, { payload }: PayloadAction<Me>) {
      state.user = payload;
    },
    loggedOut() {
      return { ...initialState, status: 'anonymous' as const };
    },
  },
  selectors: {
    selectAuth: (state) => state,
    selectUser: (state) => state.user,
    selectAccessToken: (state) => state.accessToken,
  },
});

export const { bootstrapStarted, credentialsReceived, userUpdated, loggedOut } = authSlice.actions;
export const { selectAuth, selectUser, selectAccessToken } = authSlice.selectors;
export default authSlice;
