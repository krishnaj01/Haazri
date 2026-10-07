import type { ReactNode } from 'react';

import { BrandMark } from '@/components/layout/BrandMark';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Card, Heading, Text } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

interface AuthLayoutProps {
  title: string;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}

/** Centered card used by sign-in, onboarding and account-status pages. */
export function AuthLayout({ title, description, children, footer }: AuthLayoutProps) {
  useDocumentTitle(title);
  return (
    <div className="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden px-4 py-10">
      <div
        aria-hidden
        className="pointer-events-none absolute -top-40 left-1/2 size-[36rem] -translate-x-1/2 rounded-pill bg-primary/15 blur-3xl"
      />
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>
      <div className="relative w-full max-w-md animate-slide-up">
        <div className="mb-8 flex justify-center">
          <BrandMark />
        </div>
        <Card className="shadow-raised sm:p-8">
          <Heading level={1} size="lg" className="text-center">
            {title}
          </Heading>
          {description && (
            <Text tone="muted" className="mt-2 text-center">
              {description}
            </Text>
          )}
          <div className="mt-6">{children}</div>
        </Card>
        {footer && <div className="mt-6 text-center">{footer}</div>}
      </div>
    </div>
  );
}
