import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { create } from 'zustand';

import type { ApiError } from '@/core';

/** Cache tags. Mutations call `invalidate(...)`; queries tagged with them refetch. */
export type QueryTag =
  | 'me'
  | 'devices'
  | 'deviceRequests'
  | 'users'
  | 'stats'
  | 'audit'
  | 'sessions'
  | 'attendance'
  | 'roster'
  | 'departments'
  | 'semesters'
  | 'courses'
  | 'offerings'
  | 'enrollments'
  | 'profiles';

interface InvalidationState {
  versions: Partial<Record<QueryTag, number>>;
  invalidate: (...tags: QueryTag[]) => void;
}

export const useInvalidation = create<InvalidationState>()((set) => ({
  versions: {},
  invalidate: (...tags) =>
    set((s) => ({ versions: { ...s.versions, ...Object.fromEntries(tags.map((t) => [t, (s.versions[t] ?? 0) + 1])) } })),
}));

export const invalidate = (...tags: QueryTag[]) => useInvalidation.getState().invalidate(...tags);

// Last good result per key: navigating back shows data instantly while revalidating.
const cache = new Map<string, unknown>();

interface QueryOptions {
  tags?: QueryTag[];
  pollMs?: number;
  enabled?: boolean;
}

/**
 * Minimal data hook: `key` identifies the request (change it to refetch with new params).
 * Stale-while-revalidate cache, tag invalidation, optional polling, race-safe.
 */
export function useApiQuery<T>(key: string, fetcher: () => Promise<T>, { tags = [], pollMs, enabled = true }: QueryOptions = {}) {
  const [data, setData] = useState<T | undefined>(() => cache.get(key) as T | undefined);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [dataKey, setDataKey] = useState(key);
  const fetcherRef = useRef(fetcher);
  useLayoutEffect(() => {
    fetcherRef.current = fetcher;
  });
  // Params changed: show that key's cached data (if any) immediately — adjusted during render.
  if (dataKey !== key) {
    setDataKey(key);
    setData(cache.get(key) as T | undefined);
    setLoading(true);
  }
  const version = useInvalidation((s) => tags.map((t) => s.versions[t] ?? 0).join('.'));
  const requestId = useRef(0);

  const run = useCallback(async () => {
    const id = ++requestId.current;
    try {
      const result = await fetcherRef.current();
      if (id !== requestId.current) return;
      cache.set(key, result);
      setData(result);
      setError(null);
    } catch (e) {
      if (id === requestId.current) setError(e as ApiError);
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, [key]);

  useEffect(() => {
    if (enabled) void run();
  }, [key, version, enabled, run]);

  useEffect(() => {
    if (!enabled || !pollMs) return;
    const timer = window.setInterval(() => void run(), pollMs);
    return () => window.clearInterval(timer);
  }, [enabled, pollMs, run]);

  const refetch = useCallback(() => {
    setLoading(true);
    return run();
  }, [run]);

  return { data, error, loading: enabled && loading && data === undefined, fetching: loading, refetch };
}

/** Wrap a mutation: tracks pending state, invalidates tags on success, rethrows ApiError. */
export function useApiMutation<A extends unknown[], R>(fn: (...args: A) => Promise<R>, tags: QueryTag[] = []) {
  const [pending, setPending] = useState(false);
  const fnRef = useRef(fn);
  useLayoutEffect(() => {
    fnRef.current = fn;
  });
  const tagKey = tags.join(',');
  const mutate = useCallback(
    async (...args: A): Promise<R> => {
      setPending(true);
      try {
        const result = await fnRef.current(...args);
        if (tagKey) invalidate(...(tagKey.split(',') as QueryTag[]));
        return result;
      } finally {
        setPending(false);
      }
    },
    [tagKey],
  );
  return [mutate, pending] as const;
}
