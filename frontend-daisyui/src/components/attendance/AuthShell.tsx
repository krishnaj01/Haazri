import React, { useEffect } from 'react';

import { BrandLogo } from '@/components/BrandLogo';
import { Typography } from '@/components/Typography';
import { Card, CardBody } from '@/components/ui/Card';
import { env } from '@/config/env';
import { useTheme } from '@/hooks/useTheme';
import { getIconComponent, type IconName } from '@/utils';

const FEATURES: { icon: IconName; title: string; desc: string }[] = [
  { icon: 'QrCode', title: 'Scan the live QR', desc: 'A new code every few seconds — screenshots expire.' },
  { icon: 'Fingerprint', title: 'Verify with your phone', desc: 'Fingerprint, face or PIN on your registered device.' },
  { icon: 'ShieldCheck', title: 'Tamper-proof records', desc: 'Every action lands in an append-only audit log.' },
];

const QUICK_THEMES = ['attendance', 'attendance-dark', 'corporate', 'night'];

interface AuthShellProps {
  title: string;
  subtitle?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

/** The template's split auth layout: branding + theme picker on the left, card on the right. */
export const AuthShell: React.FC<AuthShellProps> = ({ title, subtitle, children, footer }) => {
  const { currentTheme, themes, changeTheme } = useTheme();
  useEffect(() => {
    document.title = `${title} · ${env.appName}`;
  }, [title]);

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-gradient-to-br from-base-100 via-base-200 to-base-300 p-4">
      {/* Background: floating orbs + a CSS grid pattern */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="animate-float-slow absolute -top-24 -left-24 h-96 w-96 rounded-full bg-primary/10 blur-3xl" />
        <div className="animate-float-reverse absolute -right-24 -bottom-24 h-96 w-96 rounded-full bg-secondary/10 blur-3xl" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,color-mix(in_oklch,var(--color-base-content)_6%,transparent)_1px,transparent_1px),linear-gradient(to_bottom,color-mix(in_oklch,var(--color-base-content)_6%,transparent)_1px,transparent_1px)] bg-[size:40px_40px]" />
      </div>

      <div className="relative z-10 mx-auto grid w-full max-w-6xl items-center gap-8 lg:grid-cols-2">
        <div className="hidden flex-col items-start justify-center space-y-8 p-8 lg:flex">
          <div className="flex items-center gap-4">
            <BrandLogo size={56} />
            <div>
              <Typography variant="h1" className="font-courgette text-4xl font-bold">
                Attendance
              </Typography>
              <Typography variant="body1" className="text-base-content/60">
                Indian Institute of Technology Bhilai
              </Typography>
            </div>
          </div>
          <div className="max-w-md space-y-4">
            {FEATURES.map((f) => (
              <div key={f.title} className="flex items-center gap-4">
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-base-300 text-primary">
                  {getIconComponent(f.icon, 24)}
                </div>
                <div>
                  <Typography variant="h6" className="font-semibold">
                    {f.title}
                  </Typography>
                  <Typography variant="body2" className="text-base-content/60">
                    {f.desc}
                  </Typography>
                </div>
              </div>
            ))}
          </div>
          <div className="grid w-full max-w-md grid-cols-2 gap-3 border-t border-base-300 pt-6">
            <Typography variant="body2" className="col-span-2 font-medium text-base-content/80">
              Choose theme
            </Typography>
            {themes
              .filter((t) => QUICK_THEMES.includes(t.name))
              .map((t) => (
                <div
                  key={t.name}
                  role="button"
                  tabIndex={0}
                  onClick={() => changeTheme(t.name)}
                  onKeyDown={(e) => e.key === 'Enter' && changeTheme(t.name)}
                  className={`cursor-pointer rounded-lg border p-3 transition-all duration-200 hover:scale-105 ${
                    currentTheme.name === t.name ? 'border-primary bg-primary/20 shadow-md' : 'border-base-300 hover:border-primary/50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <Typography variant="body2" className="font-medium">
                      {t.displayName}
                    </Typography>
                    <div className="flex gap-1" data-theme={t.name}>
                      <span className="h-2 w-2 rounded-full bg-primary" />
                      <span className="h-2 w-2 rounded-full bg-secondary" />
                      <span className="h-2 w-2 rounded-full bg-accent" />
                    </div>
                  </div>
                </div>
              ))}
          </div>
        </div>

        <div className="flex justify-center lg:justify-end">
          <div className="w-full max-w-md animate-fade-in">
            <Card bordered>
              <CardBody className="p-8">
                <div className="mb-6 flex justify-center lg:hidden">
                  <BrandLogo size={64} />
                </div>
                <Typography variant="h3" className="text-center font-bold">
                  {title}
                </Typography>
                {subtitle && (
                  <Typography variant="body2" className="mt-2 text-center text-base-content/70" component="div">
                    {subtitle}
                  </Typography>
                )}
                <div className="mt-6">{children}</div>
              </CardBody>
            </Card>
            {footer && <div className="mt-6 text-center">{footer}</div>}
          </div>
        </div>
      </div>
    </div>
  );
};
