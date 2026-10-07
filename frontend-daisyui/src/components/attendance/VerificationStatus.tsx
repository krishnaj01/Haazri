import React from 'react';

import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { Steps } from '@/components/ui/Steps';
import type { ScanStep } from '@/store';
import type { QRPhase, ScanOutcome } from '@/types';
import { formatTime, getIconComponent, type IconName } from '@/utils';

interface VerificationStatusProps {
  step: ScanStep;
  phase: QRPhase | null;
  outcome: ScanOutcome | null;
  error: { code: string; message: string } | null;
  confirmedAt?: string | null;
  onRetry: () => void;
}

const RESULT: Record<ScanOutcome, { icon: IconName; title: string; body: string; tone: 'success' | 'warning' }> = {
  marked: { icon: 'CheckCircle', title: "You're checked in", body: 'Scan the final QR before the lecture ends to be marked present.', tone: 'warning' },
  confirmed: { icon: 'BadgeCheck', title: "You're marked present", body: 'Your attendance for this lecture is confirmed.', tone: 'success' },
  already_marked: { icon: 'CheckCircle', title: 'Already checked in', body: 'Wait for the final QR at the end of the lecture.', tone: 'warning' },
  already_confirmed: { icon: 'BadgeCheck', title: 'Already confirmed', body: 'Your attendance for this lecture is already complete.', tone: 'success' },
  challenge: { icon: 'Fingerprint', title: 'Verify it’s you', body: '', tone: 'warning' },
};

const TONE = {
  success: 'bg-success/15 text-success animate-pulse-ring',
  warning: 'bg-warning/15 text-warning',
  error: 'bg-error/15 text-error',
  primary: 'bg-primary/15 text-primary',
} as const;

/** What the student sees after scanning: validating → biometric prompt → result. */
export const VerificationStatus: React.FC<VerificationStatusProps> = ({ step, phase, outcome, error, confirmedAt, onRetry }) => {
  let view: { icon: IconName; tone: keyof typeof TONE; busy?: boolean; title: string; body: string };
  if (step === 'validating') {
    view = { icon: 'QrCode', tone: 'primary', busy: true, title: 'Checking the QR…', body: 'Validating against the live lecture.' };
  } else if (step === 'verifying') {
    view = {
      icon: 'Fingerprint',
      tone: 'primary',
      title: 'Confirm with your fingerprint, face or PIN',
      body: `Your phone will ask you to verify for the ${phase === 'FINAL' ? 'final' : 'start-of-lecture'} check.`,
    };
  } else if (step === 'error' && error) {
    view = { icon: 'AlertTriangle', tone: 'error', title: 'Not recorded', body: error.message };
  } else if (step === 'done' && outcome) {
    const r = RESULT[outcome];
    view = { icon: r.icon, tone: r.tone, title: r.title, body: confirmedAt ? `${r.body} (${formatTime(confirmedAt)})` : r.body };
  } else {
    return null;
  }
  const stepIndex = { validating: 0, verifying: 1, done: 2, error: 2, idle: 0, scanning: 0 }[step];

  return (
    <div className="flex animate-fade-in flex-col items-center gap-4 py-4 text-center" aria-live="polite">
      <Steps
        className="w-full"
        steps={[
          { id: 'scan', title: 'Scan', completed: stepIndex >= 0 },
          { id: 'verify', title: 'Verify', completed: stepIndex >= 1 },
          { id: 'recorded', title: 'Recorded', completed: step === 'done' },
        ]}
      />
      <span className={`flex size-20 items-center justify-center rounded-full ${TONE[view.tone]}`}>
        {view.busy ? <span className="loading loading-spinner loading-lg" /> : getIconComponent(view.icon, 40)}
      </span>
      <Typography variant="h4" className="font-semibold">
        {view.title}
      </Typography>
      <Typography variant="body1" className="max-w-sm text-base-content/70">
        {view.body}
      </Typography>
      {(step === 'error' || step === 'done') && (
        <Button variant={step === 'error' ? 'primary' : 'ghost'} outline={step === 'done'} icon={getIconComponent('QrCode', 18)} onClick={onRetry}>
          {step === 'error' ? 'Scan again' : 'Scan another code'}
        </Button>
      )}
      {step === 'verifying' && (
        <Typography variant="caption" className="flex items-center gap-1 text-base-content/50">
          {getIconComponent('ShieldCheck', 14)} Your biometric never leaves your phone.
        </Typography>
      )}
    </div>
  );
};
