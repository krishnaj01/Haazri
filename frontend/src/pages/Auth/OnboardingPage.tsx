import { useState } from 'react';
import type { IconType } from 'react-icons';
import { HiOutlineAcademicCap, HiOutlineCheckCircle, HiOutlinePresentationChartBar } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { AuthLayout } from '@/components/layout/AuthLayout';
import { Button, Callout, Stack, Text } from '@/components/ui';
import { homePathFor, useAuth } from '@/features/auth/useAuth';
import { useRegisterMutation } from '@/services/api/endpoints/auth';
import { cn } from '@/utils/cn';
import { toAppError } from '@/utils/errors';

type Choice = 'STUDENT' | 'PROFESSOR';

const OPTIONS: { value: Choice; title: string; body: string; icon: IconType }[] = [
  { value: 'STUDENT', title: "I'm a student", body: 'Scan lecture QR codes and track your attendance. Ready immediately.', icon: HiOutlineAcademicCap },
  { value: 'PROFESSOR', title: "I'm a professor", body: 'Run lectures and view attendance. An admin will verify your account first.', icon: HiOutlinePresentationChartBar },
];

export default function OnboardingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [choice, setChoice] = useState<Choice | null>(null);
  const [register, { isLoading, error }] = useRegisterMutation();

  const submit = async () => {
    if (!choice) return;
    const result = await register({ role: choice }).unwrap().catch(() => null);
    if (result) navigate(homePathFor(result.user), { replace: true });
  };

  return (
    <AuthLayout title={`Hi ${user?.name.split(' ')[0] ?? 'there'} 👋`} description="Tell us how you'll use the attendance system.">
      <Stack gap="md">
        <div role="radiogroup" aria-label="Account type" className="grid gap-3">
          {OPTIONS.map(({ value, title, body, icon: Icon }) => {
            const selected = choice === value;
            return (
              <div
                key={value}
                role="radio"
                aria-checked={selected}
                tabIndex={0}
                onClick={() => setChoice(value)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && setChoice(value)}
                className={cn(
                  'flex cursor-pointer gap-4 rounded-card border p-4 transition-all',
                  selected ? 'border-primary bg-primary-soft shadow-glow' : 'border-border hover:border-border-strong hover:bg-surface-hover',
                )}
              >
                <span className={cn('flex size-11 shrink-0 items-center justify-center rounded-control', selected ? 'bg-primary text-primary-fg' : 'bg-surface-muted text-fg-muted')}>
                  <Icon aria-hidden className="size-6" />
                </span>
                <div className="min-w-0 flex-1">
                  <Text weight="semibold">{title}</Text>
                  <Text tone="muted" className="mt-0.5">
                    {body}
                  </Text>
                </div>
                {selected && <HiOutlineCheckCircle aria-hidden className="size-6 shrink-0 text-primary" />}
              </div>
            );
          })}
        </div>
        {error && <Callout tone="danger">{toAppError(error).message}</Callout>}
        <Button size="lg" fullWidth disabled={!choice} loading={isLoading} onClick={submit}>
          Continue
        </Button>
        <Text tone="subtle" size="xs" className="text-center">
          This can&apos;t be changed later without contacting an administrator.
        </Text>
      </Stack>
    </AuthLayout>
  );
}
