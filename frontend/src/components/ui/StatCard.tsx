import type { ReactNode } from 'react';
import type { IconType } from 'react-icons';

import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Feedback';
import { Eyebrow } from '@/components/ui/Typography';
import { cn } from '@/utils/cn';

const ICON_TONES = {
  primary: 'bg-primary-soft text-primary-soft-fg',
  success: 'bg-success-soft text-success-soft-fg',
  warning: 'bg-warning-soft text-warning-soft-fg',
  danger: 'bg-danger-soft text-danger-soft-fg',
  info: 'bg-info-soft text-info-soft-fg',
  neutral: 'bg-surface-muted text-fg-muted',
} as const;

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon: IconType;
  tone?: keyof typeof ICON_TONES;
  hint?: ReactNode;
  loading?: boolean;
  className?: string;
}

export function StatCard({ label, value, icon: Icon, tone = 'primary', hint, loading, className }: StatCardProps) {
  return (
    <Card padding="sm" className={cn('flex items-center gap-4', className)}>
      <span className={cn('flex size-11 shrink-0 items-center justify-center rounded-control', ICON_TONES[tone])}>
        <Icon aria-hidden className="size-5" />
      </span>
      <div className="min-w-0">
        <Eyebrow>{label}</Eyebrow>
        {loading ? (
          <Skeleton className="mt-1 h-7 w-16" />
        ) : (
          <p className="text-2xl font-semibold tabular text-fg">{value}</p>
        )}
        {hint && <p className="truncate text-xs text-fg-muted">{hint}</p>}
      </div>
    </Card>
  );
}
