import type { HTMLAttributes, ReactNode } from 'react';

import { Heading, Text } from '@/components/ui/Typography';
import { cn } from '@/utils/cn';

const PADDING = { none: '', sm: 'p-4', md: 'p-5 sm:p-6' } as const;

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  padding?: keyof typeof PADDING;
  interactive?: boolean;
}

export function Card({ padding = 'md', interactive, className, ...rest }: CardProps) {
  return (
    <div
      className={cn(
        'rounded-card border border-border bg-surface shadow-subtle',
        interactive && 'transition-shadow hover:shadow-raised',
        PADDING[padding],
        className,
      )}
      {...rest}
    />
  );
}

interface CardHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

export function CardHeader({ title, description, actions, className }: CardHeaderProps) {
  return (
    <div className={cn('mb-4 flex flex-wrap items-start justify-between gap-3', className)}>
      <div className="min-w-0">
        <Heading level={3} size="md">
          {title}
        </Heading>
        {description && (
          <Text tone="muted" className="mt-0.5">
            {description}
          </Text>
        )}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
