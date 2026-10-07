import type { ButtonHTMLAttributes } from 'react';
import type { IconType } from 'react-icons';

import { Spinner } from '@/components/ui/Spinner';
import { cn } from '@/utils/cn';

const VARIANTS = {
  ghost: 'text-fg-muted hover:bg-surface-hover hover:text-fg',
  secondary: 'border border-border bg-surface text-fg hover:bg-surface-hover',
  danger: 'text-danger hover:bg-danger-soft',
} as const;
const SIZES = { sm: 'size-8 [&>svg]:size-4', md: 'size-10 [&>svg]:size-5' } as const;

interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon: IconType;
  /** Required: icon-only buttons need an accessible name. */
  label: string;
  variant?: keyof typeof VARIANTS;
  size?: keyof typeof SIZES;
  loading?: boolean;
}

export function IconButton({ icon: Icon, label, variant = 'ghost', size = 'md', loading, className, ...rest }: IconButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cn(
        'inline-flex cursor-pointer items-center justify-center rounded-control transition-colors disabled:opacity-50',
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...rest}
    >
      {loading ? <Spinner size="sm" /> : <Icon aria-hidden />}
    </button>
  );
}
