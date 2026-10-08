import axios, { type AxiosError, type AxiosInstance, type AxiosRequestConfig } from 'axios';

import { env } from '@/config/env';
import type { TokenResponse } from '@/types';
import { messageFor } from '@/utils/errors';

/** Every failed request rejects with this (backend envelope: {"error": {code, message, details}}). */
export interface ApiError {
  code: string;
  message: string;
  status: number;
  details?: unknown;
}

type SessionListener = (session: TokenResponse | null) => void;
type RetriableConfig = AxiosRequestConfig & { _retried?: boolean };

const REFRESHABLE = new Set(['token_expired', 'invalid_token', 'missing_token']);

class ApiClient {
  private readonly instance: AxiosInstance;
  /** In memory only — never localStorage. The refresh token is an httpOnly cookie. */
  private accessToken: string | null = null;
  private refreshing: Promise<boolean> | null = null;
  private listeners = new Set<SessionListener>();

  constructor() {
    this.instance = axios.create({
      baseURL: env.apiBase,
      timeout: 30_000,
      withCredentials: true,
      // No fixed Content-Type: axios sends JSON for plain objects and multipart (with the
      // boundary) for FormData. Forcing JSON here made axios serialise uploads as JSON.
    });

    this.instance.interceptors.request.use((config) => {
      if (this.accessToken) config.headers.Authorization = `Bearer ${this.accessToken}`;
      return config;
    });

    this.instance.interceptors.response.use(
      (response) => response,
      async (error: AxiosError<{ error?: { code?: string } }>) => {
        const original = error.config as RetriableConfig | undefined;
        const code = error.response?.data?.error?.code;
        const isRefreshCall = original?.url?.startsWith('/auth/refresh');
        if (error.response?.status === 401 && code && REFRESHABLE.has(code) && original && !original._retried && !isRefreshCall) {
          original._retried = true;
          if (await this.refreshSession()) return this.instance(original);
        }
        return Promise.reject(ApiClient.toApiError(error));
      },
    );
  }

  static toApiError(error: unknown): ApiError {
    if (axios.isAxiosError(error)) {
      if (!error.response) return { code: 'network_error', message: messageFor('network_error'), status: 0 };
      const body = error.response.data as { error?: { code: string; message: string; details?: unknown } };
      if (body?.error?.code) {
        const { code, message, details } = body.error;
        return { code, message: messageFor(code, message), status: error.response.status, details };
      }
      return { code: 'http_error', message: messageFor('http_error', error.message), status: error.response.status };
    }
    return { code: 'unknown', message: (error as Error)?.message ?? messageFor('unknown'), status: 0 };
  }

  // ---- session ---------------------------------------------------------------------------
  onSessionChange(listener: SessionListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  setSession(session: TokenResponse | null): void {
    this.accessToken = session?.access_token ?? null;
    this.listeners.forEach((l) => l(session));
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  /**
   * Refresh tokens rotate and presenting a used one revokes the whole session, so refreshes
   * never overlap: single-flight in this tab, serialised across tabs with the Web Locks API.
   */
  refreshSession(): Promise<boolean> {
    const run = async () => {
      try {
        const { data } = await this.instance.post<TokenResponse>('/auth/refresh');
        this.setSession(data);
        return true;
      } catch {
        this.setSession(null);
        return false;
      }
    };
    this.refreshing ??= (navigator.locks?.request ? navigator.locks.request('auth-refresh', run) : run()).finally(
      () => {
        this.refreshing = null;
      },
    );
    return this.refreshing;
  }

  // ---- verbs (resolve with the response body) ------------------------------------------------
  async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    return (await this.instance.get<T>(url, config)).data;
  }

  async post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return (await this.instance.post<T>(url, data, config)).data;
  }

  async patch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return (await this.instance.patch<T>(url, data, config)).data;
  }

  async put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    return (await this.instance.put<T>(url, data, config)).data;
  }

  async delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
    return (await this.instance.delete<T>(url, config)).data;
  }

  /** Authenticated file download (e.g. CSV) — never puts the token in a URL. */
  async download(url: string, fallbackName: string): Promise<void> {
    const response = await this.instance.get<Blob>(url, { responseType: 'blob' });
    const disposition = String(response.headers['content-disposition'] ?? '');
    const name = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? fallbackName;
    const href = URL.createObjectURL(response.data);
    const link = Object.assign(document.createElement('a'), { href, download: name });
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(href);
  }
}

export const apiClient = new ApiClient();
export default apiClient;
