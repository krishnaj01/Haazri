import { env } from '@/config/env';
import { apiClient } from '@/core';
import type { Me, TokenResponse } from '@/types';

export const authApi = {
  /** Full-page redirect into the backend's Google OIDC flow (domain restricted server-side). */
  googleLoginUrl: (next = '/') =>
    `${env.apiBase}/auth/google/login?next=${encodeURIComponent(next)}&origin=${encodeURIComponent(window.location.origin)}`,
  me: () => apiClient.get<Me>('/auth/me'),
  register: (role: 'STUDENT' | 'PROFESSOR') => apiClient.post<TokenResponse>('/auth/register', { role }),
  logout: () => apiClient.post<{ message: string }>('/auth/logout'),
};
