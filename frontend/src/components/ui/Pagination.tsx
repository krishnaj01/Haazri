import { HiChevronLeft, HiChevronRight } from 'react-icons/hi2';

import { IconButton } from '@/components/ui/IconButton';
import { Text } from '@/components/ui/Typography';

interface PaginationProps {
  page: number;
  pages: number;
  total: number;
  onPageChange: (page: number) => void;
}

export function Pagination({ page, pages, total, onPageChange }: PaginationProps) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between gap-3 border-t border-border px-4 py-3">
      <Text tone="muted" size="xs">
        Page {page} of {pages} · {total} total
      </Text>
      <div className="flex gap-1">
        <IconButton icon={HiChevronLeft} label="Previous page" size="sm" variant="secondary" disabled={page <= 1} onClick={() => onPageChange(page - 1)} />
        <IconButton icon={HiChevronRight} label="Next page" size="sm" variant="secondary" disabled={page >= pages} onClick={() => onPageChange(page + 1)} />
      </div>
    </nav>
  );
}
