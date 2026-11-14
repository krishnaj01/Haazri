import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { AuthShell } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { homePathFor } from '@/config/navigation';
import { useAuthStore } from '@/store';
import { getIconComponent, toAppError, type IconName } from '@/utils';

type Choice = 'STUDENT' | 'PROFESSOR';

const OPTIONS: { value: Choice; title: string; body: string; icon: IconName }[] = [
  { value: 'STUDENT', title: "I'm a student", body: 'Scan lecture QR codes and track your attendance. Ready immediately.', icon: 'GraduationCap' },
  { value: 'PROFESSOR', title: "I'm a professor", body: 'Run lectures and view attendance. An admin verifies your account first.', icon: 'Presentation' },
];

export default function OnboardingPage() {
  const { user, register } = useAuthStore();
  const navigate = useNavigate();
  const [choice, setChoice] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!choice) return;
    setBusy(true);
    setError(null);
    try {
      const me = await register(choice);
      navigate(homePathFor(me), { replace: true });
    } catch (e) {
      setError(toAppError(e).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title={`Hi ${user?.name.split(' ')[0] ?? 'there'} 👋`} subtitle="Tell us how you'll use the attendance system.">
      <div className="space-y-4">
        <div role="radiogroup" aria-label="Account type" className="grid grid-cols-1 gap-3">
          {OPTIONS.map((o) => {
            const selected = choice === o.value;
            return (
              <div
                key={o.value}
                role="radio"
                aria-checked={selected}
                tabIndex={0}
                onClick={() => setChoice(o.value)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && setChoice(o.value)}
                className={`flex cursor-pointer gap-4 rounded-box border p-4 transition-all ${
                  selected ? 'border-primary bg-primary/10 shadow-md' : 'border-base-300 hover:border-primary/50 hover:bg-base-200'
                }`}
              >
                <span className={`flex size-11 shrink-0 items-center justify-center rounded-field ${selected ? 'bg-primary text-primary-content' : 'bg-base-200'}`}>
                  {getIconComponent(o.icon, 24)}
                </span>
                <div className="min-w-0 flex-1">
                  <Typography variant="body1" className="font-semibold">
                    {o.title}
                  </Typography>
                  <Typography variant="body2" className="text-base-content/70">
                    {o.body}
                  </Typography>
                </div>
                {selected && <span className="text-primary">{getIconComponent('CheckCircle', 22)}</span>}
              </div>
            );
          })}
        </div>
        {error && <Alert variant="error">{error}</Alert>}
        <Button block size="lg" disabled={!choice} loading={busy} onClick={submit}>
          Continue
        </Button>
        <Typography variant="caption" className="block text-center text-base-content/65">
          This can&apos;t be changed later without contacting an administrator.
        </Typography>
      </div>
    </AuthShell>
  );
}
