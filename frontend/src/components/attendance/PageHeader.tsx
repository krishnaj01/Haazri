import React, { useEffect } from 'react';

import { Typography } from '@/components/Typography';
import { LinkButton } from '@/components/ui/Button';
import { appTitle } from '@/config/institution';
import { getIconComponent } from '@/utils';

interface PageHeaderProps {
  title: string;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  back?: { to: string; label: string };
}

export const PageHeader: React.FC<PageHeaderProps> = ({ title, description, actions, back }) => {
  useEffect(() => {
    document.title = `${title} · ${appTitle()}`;
  }, [title]);
  return (
    <header className="mb-6 flex flex-col gap-3">
      {back && (
        <LinkButton to={back.to} variant="ghost" size="sm" icon={getIconComponent('ChevronLeft', 16)} className="-ml-3 self-start lg:hidden">
          {back.label}
        </LinkButton>
      )}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <Typography variant="h3" className="font-bold">
            {title}
          </Typography>
          {description && (
            <Typography variant="body2" className="mt-1 text-base-content/70" component="div">
              {description}
            </Typography>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  );
};
