import type { ReactNode } from 'react';
import type { IconType } from 'react-icons';
import { HiOutlineInbox } from 'react-icons/hi2';

import { EmptyState, Skeleton } from '@/components/ui/Feedback';
import { cn } from '@/utils/cn';

export interface Column<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  align?: 'left' | 'right' | 'center';
  className?: string;
  /** Hide on small screens to keep the table readable on phones. */
  hideOnMobile?: boolean;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[] | undefined;
  rowKey: (row: T) => string;
  loading?: boolean;
  empty?: { icon?: IconType; title: string; description?: ReactNode; action?: ReactNode };
  onRowClick?: (row: T) => void;
  caption?: string;
  className?: string;
}

const ALIGN = { left: 'text-left', right: 'text-right', center: 'text-center' } as const;

export function DataTable<T>({ columns, rows, rowKey, loading, empty, onRowClick, caption, className }: DataTableProps<T>) {
  const cellClass = (c: Column<T>) => cn('px-4 py-3', ALIGN[c.align ?? 'left'], c.hideOnMobile && 'hidden md:table-cell', c.className);

  if (!loading && rows && rows.length === 0 && empty) {
    return <EmptyState icon={empty.icon ?? HiOutlineInbox} title={empty.title} description={empty.description} action={empty.action} />;
  }

  return (
    <div className={cn('overflow-x-auto scrollbar-thin', className)}>
      <table className="w-full border-collapse text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-border">
            {columns.map((c) => (
              <th key={c.key} scope="col" className={cn(cellClass(c), 'py-2.5 text-xs font-semibold tracking-wide text-fg-subtle uppercase')}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: 4 }, (_, i) => (
                <tr key={i} className="border-b border-border last:border-0">
                  {columns.map((c) => (
                    <td key={c.key} className={cellClass(c)}>
                      <Skeleton className="h-4 w-full max-w-40" />
                    </td>
                  ))}
                </tr>
              ))
            : rows?.map((row) => (
                <tr
                  key={rowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn(
                    'border-b border-border transition-colors last:border-0',
                    onRowClick && 'cursor-pointer hover:bg-surface-hover',
                  )}
                >
                  {columns.map((c) => (
                    <td key={c.key} className={cn(cellClass(c), 'text-fg')}>
                      {c.cell(row)}
                    </td>
                  ))}
                </tr>
              ))}
        </tbody>
      </table>
    </div>
  );
}
