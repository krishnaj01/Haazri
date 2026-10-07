import { useCallback, useState } from 'react';

import { PAGE_SIZE } from '@/config/constants';

/**
 * Filter state for list pages. Changing any filter resets to page 1, so a single
 * `query` object can be passed straight to an RTK Query hook.
 */
export function usePaginatedFilters<F extends object>(initial: F, size = PAGE_SIZE) {
  const [filters, setFilters] = useState(initial);
  const [page, setPage] = useState(1);

  const setFilter = useCallback(<K extends keyof F>(key: K, value: F[K]) => {
    setFilters((f) => ({ ...f, [key]: value }));
    setPage(1);
  }, []);

  return { filters, setFilter, page, setPage, query: { ...filters, page, size } };
}
