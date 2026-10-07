import { LuScanLine } from 'react-icons/lu';

import { cn } from '@/utils/cn';

export function BrandMark({ compact, className }: { compact?: boolean; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <span className="flex size-9 items-center justify-center rounded-control bg-primary text-primary-fg shadow-raised">
        <LuScanLine aria-hidden className="size-5" />
      </span>
      {!compact && (
        <span className="leading-tight">
          <span className="block text-sm font-semibold text-fg">IIT Bhilai</span>
          <span className="block text-xs text-fg-muted">Attendance</span>
        </span>
      )}
    </span>
  );
}
