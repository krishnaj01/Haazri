import type { ReactNode } from 'react';
import type { IconType } from 'react-icons';

import { cn } from '@/utils/cn';

const TONES = {
  neutral: 'bg-surface-muted text-fg-muted',
  primary: 'bg-primary-soft text-primary-soft-fg',
  success: 'bg-success-soft text-success-soft-fg',
  warning: 'bg-warning-soft text-warning-soft-fg',
  danger: 'bg-danger-soft text-danger-soft-fg',
  info: 'bg-info-soft text-info-soft-fg',
} as const;

const DOTS = {
  neutral: 'bg-fg-subtle',
  primary: 'bg-primary',
  success: 'bg-success',
  warning: 'bg-warning',
  danger: 'bg-danger',
  info: 'bg-info',
} as const;

export type Tone = keyof typeof TONES;

interface BadgeProps {
  tone?: Tone;
  icon?: IconType;
  /** A status dot; `pulse` animates it for live states. */
  dot?: boolean | 'pulse';
  className?: string;
  children: ReactNode;
}

export function Badge({ tone = 'neutral', icon: Icon, dot, className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-pill px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
        TONES[tone],
        className,
      )}
    >
      {dot && <span className={cn('size-1.5 rounded-pill', DOTS[tone], dot === 'pulse' && 'animate-shimmer')} />}
      {Icon && <Icon aria-hidden className="size-3.5" />}
      {children}
    </span>
  );
}
