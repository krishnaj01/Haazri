import type { ReactNode } from 'react';
import type { IconType } from 'react-icons';
import {
  HiOutlineCheckBadge,
  HiOutlineCheckCircle,
  HiOutlineExclamationTriangle,
  HiOutlineFingerPrint,
  HiOutlineQrCode,
  HiOutlineShieldCheck,
} from 'react-icons/hi2';

import { Button, Heading, Spinner, Text } from '@/components/ui';
import type { ScanStep } from '@/features/attendance/attendanceSlice';
import type { QRPhase, ScanOutcome } from '@/types/domain';
import { cn } from '@/utils/cn';
import { formatTime } from '@/utils/format';

interface VerificationStatusProps {
  step: ScanStep;
  phase: QRPhase | null;
  outcome: ScanOutcome | null;
  error: { code: string; message: string } | null;
  confirmedAt?: string | null;
  onRetry: () => void;
}

const RESULT: Record<ScanOutcome, { icon: IconType; title: string; body: string; tone: 'success' | 'warning' }> = {
  marked: { icon: HiOutlineCheckCircle, title: "You're checked in", body: 'Scan the final QR before the lecture ends to be marked present.', tone: 'warning' },
  confirmed: { icon: HiOutlineCheckBadge, title: "You're marked present", body: 'Your attendance for this lecture is confirmed.', tone: 'success' },
  already_marked: { icon: HiOutlineCheckCircle, title: 'Already checked in', body: 'Wait for the final QR at the end of the lecture.', tone: 'warning' },
  already_confirmed: { icon: HiOutlineCheckBadge, title: 'Already confirmed', body: 'Your attendance for this lecture is already complete.', tone: 'success' },
  challenge: { icon: HiOutlineFingerPrint, title: 'Verify it’s you', body: '', tone: 'warning' },
};

const TONE = { success: 'bg-success-soft text-success', warning: 'bg-warning-soft text-warning', danger: 'bg-danger-soft text-danger', primary: 'bg-primary-soft text-primary' } as const;

function Hero({ icon: Icon, tone, busy }: { icon: IconType; tone: keyof typeof TONE; busy?: boolean }) {
  return (
    <span className={cn('relative flex size-20 items-center justify-center rounded-pill', TONE[tone], tone === 'success' && 'animate-pulse-ring')}>
      {busy ? <Spinner size="lg" /> : <Icon aria-hidden className="size-10" />}
    </span>
  );
}

/** What the student sees after scanning: validating → biometric prompt → result. */
export function VerificationStatus({ step, phase, outcome, error, confirmedAt, onRetry }: VerificationStatusProps) {
  let content: { hero: ReactNode; title: string; body: string };
  if (step === 'validating') {
    content = { hero: <Hero icon={HiOutlineQrCode} tone="primary" busy />, title: 'Checking the QR…', body: 'Validating against the live lecture.' };
  } else if (step === 'verifying') {
    content = {
      hero: <Hero icon={HiOutlineFingerPrint} tone="primary" />,
      title: 'Confirm with your fingerprint, face or PIN',
      body: `Your phone will ask you to verify for the ${phase === 'FINAL' ? 'final' : 'start-of-lecture'} check.`,
    };
  } else if (step === 'error' && error) {
    content = { hero: <Hero icon={HiOutlineExclamationTriangle} tone="danger" />, title: 'Not recorded', body: error.message };
  } else if (step === 'done' && outcome) {
    const r = RESULT[outcome];
    content = {
      hero: <Hero icon={r.icon} tone={r.tone} />,
      title: r.title,
      body: confirmedAt ? `${r.body} (${formatTime(confirmedAt)})` : r.body,
    };
  } else {
    return null;
  }

  return (
    <div className="flex animate-fade-in flex-col items-center gap-4 py-6 text-center" aria-live="polite">
      {content.hero}
      <Heading level={2} size="lg">
        {content.title}
      </Heading>
      <Text tone="muted" size="base" className="max-w-sm">
        {content.body}
      </Text>
      {(step === 'error' || step === 'done') && (
        <Button variant={step === 'error' ? 'primary' : 'secondary'} icon={HiOutlineQrCode} onClick={onRetry} className="mt-2">
          {step === 'error' ? 'Scan again' : 'Scan another code'}
        </Button>
      )}
      {step === 'verifying' && (
        <Text tone="subtle" size="xs" className="flex items-center gap-1">
          <HiOutlineShieldCheck aria-hidden /> Your biometric never leaves your phone.
        </Text>
      )}
    </div>
  );
}
