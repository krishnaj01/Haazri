import type { ReactNode } from 'react';
import type { IconType } from 'react-icons';
import { HiOutlineCheckCircle, HiOutlineExclamationTriangle, HiOutlineInformationCircle, HiOutlineXCircle } from 'react-icons/hi2';

import { Heading, Text } from '@/components/ui/Typography';
import { cn } from '@/utils/cn';

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn('animate-shimmer rounded-control bg-surface-muted', className)} />;
}

interface EmptyStateProps {
  icon: IconType;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({ icon: Icon, title, description, action, className }: EmptyStateProps) {
  return (
    <div className={cn('flex flex-col items-center gap-3 px-6 py-12 text-center', className)}>
      <span className="flex size-12 items-center justify-center rounded-pill bg-surface-muted text-fg-subtle">
        <Icon aria-hidden className="size-6" />
      </span>
      <Heading level={3} size="sm">
        {title}
      </Heading>
      {description && (
        <Text tone="muted" className="max-w-sm">
          {description}
        </Text>
      )}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

const CALLOUT = {
  info: { icon: HiOutlineInformationCircle, className: 'border-info/30 bg-info-soft text-info-soft-fg' },
  success: { icon: HiOutlineCheckCircle, className: 'border-success/30 bg-success-soft text-success-soft-fg' },
  warning: { icon: HiOutlineExclamationTriangle, className: 'border-warning/40 bg-warning-soft text-warning-soft-fg' },
  danger: { icon: HiOutlineXCircle, className: 'border-danger/30 bg-danger-soft text-danger-soft-fg' },
} as const;

interface CalloutProps {
  tone?: keyof typeof CALLOUT;
  title?: ReactNode;
  icon?: IconType;
  action?: ReactNode;
  className?: string;
  children?: ReactNode;
}

export function Callout({ tone = 'info', title, icon, action, className, children }: CalloutProps) {
  const Icon = icon ?? CALLOUT[tone].icon;
  return (
    <div role={tone === 'danger' ? 'alert' : 'status'} className={cn('flex gap-3 rounded-card border p-4', CALLOUT[tone].className, className)}>
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
      <div className="min-w-0 flex-1 text-sm">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cn(title && 'mt-0.5', 'opacity-90')}>{children}</div>}
      </div>
      {action && <div className="shrink-0 self-center">{action}</div>}
    </div>
  );
}

interface ProgressBarProps {
  value: number; // 0-100
  tone?: 'primary' | 'success' | 'warning' | 'danger';
  label?: string;
  className?: string;
}

const BAR_TONES = { primary: 'bg-primary', success: 'bg-success', warning: 'bg-warning', danger: 'bg-danger' } as const;

export function ProgressBar({ value, tone = 'primary', label, className }: ProgressBarProps) {
  const pct = Math.min(100, Math.max(0, value));
  return (
    <div
      role="progressbar"
      aria-valuenow={Math.round(pct)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
      className={cn('h-2 w-full overflow-hidden rounded-pill bg-surface-muted', className)}
    >
      <div className={cn('h-full rounded-pill transition-[width] duration-500', BAR_TONES[tone])} style={{ width: `${pct}%` }} />
    </div>
  );
}
