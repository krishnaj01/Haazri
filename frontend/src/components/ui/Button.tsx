import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from 'react';
import type { IconType } from 'react-icons';
import { Link, type LinkProps } from 'react-router';

import { Spinner } from '@/components/ui/Spinner';
import { cn } from '@/utils/cn';

const VARIANTS = {
  primary: 'bg-primary text-primary-fg shadow-subtle hover:bg-primary-hover',
  secondary: 'border border-border bg-surface text-fg shadow-subtle hover:bg-surface-hover',
  soft: 'bg-primary-soft text-primary-soft-fg hover:brightness-95',
  ghost: 'text-fg-muted hover:bg-surface-hover hover:text-fg',
  danger: 'bg-danger text-white shadow-subtle hover:bg-danger-hover',
  'danger-soft': 'bg-danger-soft text-danger-soft-fg hover:brightness-95',
} as const;

const SIZES = {
  sm: 'h-8 gap-1.5 px-3 text-sm',
  md: 'h-10 gap-2 px-4 text-sm',
  lg: 'h-12 gap-2.5 px-6 text-base',
} as const;

const ICON_SIZES = { sm: 'size-4', md: 'size-4.5', lg: 'size-5' } as const;

export type ButtonVariant = keyof typeof VARIANTS;
export type ButtonSize = keyof typeof SIZES;

interface StyleProps {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

export function buttonStyles({ variant = 'primary', size = 'md', fullWidth }: StyleProps = {}) {
  return cn(
    'inline-flex shrink-0 cursor-pointer items-center justify-center rounded-control font-medium whitespace-nowrap',
    'transition-[background-color,color,filter,box-shadow] duration-150 select-none',
    'disabled:pointer-events-none disabled:opacity-50',
    VARIANTS[variant],
    SIZES[size],
    fullWidth && 'w-full',
  );
}

interface ContentProps {
  icon?: IconType;
  trailingIcon?: IconType;
  loading?: boolean;
  size?: ButtonSize;
  children?: ReactNode;
}

function ButtonContent({ icon: Icon, trailingIcon: Trailing, loading, size = 'md', children }: ContentProps) {
  return (
    <>
      {loading ? <Spinner size="sm" /> : Icon && <Icon aria-hidden className={ICON_SIZES[size]} />}
      {children}
      {Trailing && !loading && <Trailing aria-hidden className={ICON_SIZES[size]} />}
    </>
  );
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, StyleProps, Omit<ContentProps, 'size'> {}

export function Button({
  variant,
  size,
  fullWidth,
  icon,
  trailingIcon,
  loading,
  className,
  children,
  type = 'button',
  disabled,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(buttonStyles({ variant, size, fullWidth }), className)}
      {...rest}
    >
      <ButtonContent icon={icon} trailingIcon={trailingIcon} loading={loading} size={size}>
        {children}
      </ButtonContent>
    </button>
  );
}

export interface LinkButtonProps extends LinkProps, StyleProps, Omit<ContentProps, 'size' | 'loading'> {}

/** A router link that looks like a Button. */
export function LinkButton({ variant, size, fullWidth, icon, trailingIcon, className, children, ...rest }: LinkButtonProps) {
  return (
    <Link className={cn(buttonStyles({ variant, size, fullWidth }), className)} {...rest}>
      <ButtonContent icon={icon} trailingIcon={trailingIcon} size={size}>
        {children}
      </ButtonContent>
    </Link>
  );
}

export interface AnchorButtonProps
  extends AnchorHTMLAttributes<HTMLAnchorElement>,
    StyleProps,
    Omit<ContentProps, 'size' | 'loading'> {}

/** A full-page navigation (e.g. to the OAuth endpoint) styled as a Button. */
export function AnchorButton({ variant, size, fullWidth, icon, trailingIcon, className, children, ...rest }: AnchorButtonProps) {
  return (
    <a className={cn(buttonStyles({ variant, size, fullWidth }), className)} {...rest}>
      <ButtonContent icon={icon} trailingIcon={trailingIcon} size={size}>
        {children}
      </ButtonContent>
    </a>
  );
}
