import type { ReactNode } from 'react';
import { HiArrowLeft } from 'react-icons/hi2';

import { Heading, LinkButton, Text } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

interface PageHeaderProps {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  back?: { to: string; label: string };
}

export function PageHeader({ title, description, actions, back }: PageHeaderProps) {
  useDocumentTitle(title);
  return (
    <header className="mb-6 flex flex-col gap-4 sm:mb-8">
      {back && (
        <LinkButton to={back.to} variant="ghost" size="sm" icon={HiArrowLeft} className="-ml-3 self-start">
          {back.label}
        </LinkButton>
      )}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <Heading level={1} size="xl">
            {title}
          </Heading>
          {description && (
            <Text tone="muted" size="base" className="mt-1">
              {description}
            </Text>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </header>
  );
}
