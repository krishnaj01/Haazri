import { create } from 'zustand';

import { authApi } from '@/api';
import { apiClient } from '@/core';
import type { Me, TokenResponse } from '@/types';

export type AuthStatus = 'idle' | 'loading' | 'authenticated' | 'anonymous';

interface AuthStore {
  status: AuthStatus;
  user: Me | null;
  /** Exchange the httpOnly refresh cookie (if any) for an access token. Runs once. */
  bootstrap: () => Promise<void>;
  /** Re-read /auth/me (e.g. after device registration or approval). */
  refreshUser: () => Promise<Me | null>;
  /** Get a new access token (its status/role claims may have changed). */
  refreshSession: () => Promise<boolean>;
  register: (role: 'STUDENT' | 'PROFESSOR') => Promise<Me>;
  logout: () => Promise<void>;
}

let bootstrapped = false;

/**
 * Unlike the template, nothing sensitive is persisted: the access token lives only in the
 * API client's memory and the refresh token is an httpOnly cookie set by the backend.
 */
export const useAuthStore = create<AuthStore>()((set) => ({
  status: 'idle',
  user: null,

  bootstrap: async () => {
    if (bootstrapped) return;
    bootstrapped = true;
    set({ status: 'loading' });
    await apiClient.refreshSession();
  },

  refreshUser: async () => {
    try {
      const user = await authApi.me();
      set({ user });
      return user;
    } catch {
      return null;
    }
  },

  refreshSession: () => apiClient.refreshSession(),

  register: async (role) => {
    const session = await authApi.register(role);
    apiClient.setSession(session);
    return session.user;
  },

  logout: async () => {
    try {
      await authApi.logout();
    } finally {
      apiClient.setSession(null);
    }
  },
}));

// Keep the store in sync with whatever the API client learns (refresh, register, logout).
apiClient.onSessionChange((session: TokenResponse | null) =>
  useAuthStore.setState(session ? { status: 'authenticated', user: session.user } : { status: 'anonymous', user: null }),
);
