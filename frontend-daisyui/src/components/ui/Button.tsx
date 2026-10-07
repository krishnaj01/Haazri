import React from 'react';
import { Link, type LinkProps } from 'react-router-dom';

type ButtonVariant = 'primary' | 'secondary' | 'accent' | 'neutral' | 'ghost' | 'link' | 'info' | 'success' | 'warning' | 'error';
type ButtonSize = 'xs' | 'sm' | 'md' | 'lg';

interface StyleProps {
  variant?: ButtonVariant;
  size?: ButtonSize;
  outline?: boolean;
  soft?: boolean;
  glass?: boolean;
  wide?: boolean;
  block?: boolean;
  circle?: boolean;
  square?: boolean;
  /** Leading icon (e.g. a react-icons element). */
  icon?: React.ReactNode;
}

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, StyleProps {
  loading?: boolean;
  children?: React.ReactNode;
}

export const buttonClasses = ({
  variant = 'primary',
  size = 'md',
  outline,
  soft,
  glass,
  wide,
  block,
  circle,
  square,
}: StyleProps, className = '') =>
  [
    'btn',
    `btn-${variant}`,
    `btn-${size}`,
    outline && 'btn-outline',
    soft && 'btn-soft',
    glass && 'glass',
    wide && 'btn-wide',
    block && 'btn-block',
    circle && 'btn-circle',
    square && 'btn-square',
    className,
  ]
    .filter(Boolean)
    .join(' ');

export const Button: React.FC<ButtonProps> = ({
  variant,
  size,
  outline,
  soft,
  glass,
  wide,
  block,
  circle,
  square,
  icon,
  loading = false,
  disabled = false,
  className = '',
  type = 'button',
  children,
  ...props
}) => (
  <button
    type={type}
    className={buttonClasses({ variant, size, outline, soft, glass, wide, block, circle, square }, className)}
    disabled={disabled || loading}
    aria-busy={loading || undefined}
    {...props}
  >
    {loading ? <span className="loading loading-spinner loading-sm" /> : icon}
    {children}
  </button>
);

/** A react-router link styled as a button. */
export const LinkButton: React.FC<LinkProps & StyleProps> = ({
  variant, size, outline, soft, glass, wide, block, circle, square, icon, className = '', children, ...props
}) => (
  <Link className={buttonClasses({ variant, size, outline, soft, glass, wide, block, circle, square }, className)} {...props}>
    {icon}
    {children}
  </Link>
);

/** A full-page navigation (e.g. the OAuth redirect) styled as a button. */
export const AnchorButton: React.FC<React.AnchorHTMLAttributes<HTMLAnchorElement> & StyleProps> = ({
  variant, size, outline, soft, glass, wide, block, circle, square, icon, className = '', children, ...props
}) => (
  <a className={buttonClasses({ variant, size, outline, soft, glass, wide, block, circle, square }, className)} {...props}>
    {icon}
    {children}
  </a>
);
