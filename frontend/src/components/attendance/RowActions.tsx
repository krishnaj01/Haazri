import React from 'react';

import { Button } from '@/components/ui/Button';
import { Tooltip } from '@/components/ui/Tooltip';
import { getIconComponent, type IconName } from '@/utils';

export interface RowAction {
  label: string;
  icon: IconName;
  onClick: () => void;
  /** Destructive actions are tinted red. */
  danger?: boolean;
  disabled?: boolean;
}

/** Inline icon buttons for a table row (edit, delete, …), each with a tooltip. */
export const RowActions: React.FC<{ actions: RowAction[] }> = ({ actions }) => (
  <div className="flex items-center justify-end gap-1" onClick={(e) => e.stopPropagation()}>
    {actions.map((a) => (
      <Tooltip key={a.label} tip={a.label} position="top">
        <Button
          variant="ghost"
          size="sm"
          square
          aria-label={a.label}
          disabled={a.disabled}
          className={a.danger ? 'text-error hover:bg-error/10' : 'text-base-content/70 hover:text-base-content'}
          icon={getIconComponent(a.icon, 16)}
          onClick={a.onClick}
        />
      </Tooltip>
    ))}
  </div>
);
