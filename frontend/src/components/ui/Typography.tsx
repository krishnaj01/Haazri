import type { HTMLAttributes, ReactNode } from 'react';

import { cn } from '@/utils/cn';

const HEADING_SIZES = {
  display: 'text-3xl font-bold tracking-tight sm:text-display',
  xl: 'text-2xl font-semibold tracking-tight',
  lg: 'text-xl font-semibold tracking-tight',
  md: 'text-lg font-semibold',
  sm: 'text-base font-semibold',
} as const;

interface HeadingProps extends HTMLAttributes<HTMLHeadingElement> {
  level?: 1 | 2 | 3 | 4;
  size?: keyof typeof HEADING_SIZES;
}

export function Heading({ level = 2, size = 'lg', className, ...rest }: HeadingProps) {
  const Tag = `h${level}` as const;
  return <Tag className={cn('text-fg', HEADING_SIZES[size], className)} {...rest} />;
}

const TONES = {
  default: 'text-fg',
  muted: 'text-fg-muted',
  subtle: 'text-fg-subtle',
  danger: 'text-danger',
  success: 'text-success',
  primary: 'text-primary',
} as const;
const SIZES = { xs: 'text-xs', sm: 'text-sm', base: 'text-base', lg: 'text-lg' } as const;
const WEIGHTS = { regular: 'font-regular', medium: 'font-medium', semibold: 'font-semibold' } as const;

interface TextProps extends HTMLAttributes<HTMLElement> {
  as?: 'p' | 'span' | 'div';
  tone?: keyof typeof TONES;
  size?: keyof typeof SIZES;
  weight?: keyof typeof WEIGHTS;
  mono?: boolean;
}

export function Text({ as: Tag = 'p', tone = 'default', size = 'sm', weight = 'regular', mono, className, ...rest }: TextProps) {
  return (
    <Tag
      className={cn(TONES[tone], SIZES[size], WEIGHTS[weight], mono && 'font-mono tabular', className)}
      {...rest}
    />
  );
}

/** Small uppercase label used above values and sections. */
export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn('text-2xs font-semibold tracking-wide text-fg-subtle uppercase', className)}>{children}</span>;
}
