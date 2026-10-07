import React from 'react';
import { LuCircleCheck, LuCircleX, LuInfo, LuTriangleAlert } from 'react-icons/lu';

type AlertVariant = 'info' | 'success' | 'warning' | 'error';

interface AlertProps {
  variant?: AlertVariant;
  children: React.ReactNode;
  className?: string;
  icon?: React.ReactNode;
  onClose?: () => void;
}

const defaultIcons = {
  info: <LuInfo aria-hidden className="h-6 w-6 shrink-0" />,
  success: <LuCircleCheck aria-hidden className="h-6 w-6 shrink-0" />,
  warning: <LuTriangleAlert aria-hidden className="h-6 w-6 shrink-0" />,
  error: <LuCircleX aria-hidden className="h-6 w-6 shrink-0" />,
};

export const Alert: React.FC<AlertProps> = ({
  variant = 'info',
  children,
  className = '',
  icon,
  onClose,
}) => {
  const classes = [
    'alert',
    `alert-${variant}`,
    className
  ].filter(Boolean).join(' ');

  const displayIcon = icon !== undefined ? icon : defaultIcons[variant];

  return (
    <div className={classes}>
      {displayIcon}
      <span>{children}</span>
      {onClose && (
        <button className="btn btn-sm btn-circle btn-ghost ml-auto" onClick={onClose}>
          ✕
        </button>
      )}
    </div>
  );
};