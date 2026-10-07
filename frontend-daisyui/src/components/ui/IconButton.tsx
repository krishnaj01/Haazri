import React from 'react';

interface IconButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  /** Accessible name (also shown as the native tooltip). */
  label?: string;
  children: React.ReactNode;
}

/** Bare icon button used by the layout's icon rail and floating actions. */
export const IconButton: React.FC<IconButtonProps> = ({ label, title, type = 'button', children, ...props }) => (
  <button type={type} aria-label={label ?? title} title={title ?? label} {...props}>
    {children}
  </button>
);
