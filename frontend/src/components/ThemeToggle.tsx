import React from 'react';

import { Button } from '@/components/ui/Button';
import { Tooltip } from '@/components/ui/Tooltip';
import { useTheme } from '@/hooks/useTheme';
import { getIconComponent } from '@/utils';

/** Switches between the IIT Bhilai light and dark themes. */
export const ThemeToggle: React.FC<{ className?: string }> = ({ className = '' }) => {
  const { currentTheme, toggleTheme } = useTheme();
  const label = currentTheme.isDark ? 'Switch to light theme' : 'Switch to dark theme';
  return (
    <Tooltip tip={label} position="bottom">
      <Button
        variant="ghost"
        square
        size="sm"
        aria-label={label}
        className={className}
        icon={getIconComponent(currentTheme.isDark ? 'Sun' : 'Moon', 18)}
        onClick={toggleTheme}
      />
    </Tooltip>
  );
};
