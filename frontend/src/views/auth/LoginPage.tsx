import { FcGoogle } from 'react-icons/fc';
import { useSearchParams } from 'react-router-dom';

import { authApi } from '@/api';
import { AuthShell } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { AnchorButton } from '@/components/ui/Button';
import { domainsText } from '@/config/institution';
import { getIconComponent, messageFor } from '@/utils';

export default function LoginPage() {
  const [params] = useSearchParams();
  const error = params.get('error');
  const next = params.get('next') ?? '/';

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Mark attendance with a quick scan and your fingerprint — no app to install."
      footer={
        <Typography variant="caption" className="flex items-center justify-center gap-1.5 text-base-content/70">
          {getIconComponent('ShieldCheck', 14)} Only {domainsText()} accounts can sign in.
        </Typography>
      }
    >
      <div className="space-y-5">
        {error && <Alert variant="error">{messageFor(error)}</Alert>}
        <AnchorButton
          href={authApi.googleLoginUrl(next)}
          variant="ghost"
          block
          size="lg"
          className="border border-base-content/20 text-base-content hover:bg-base-200"
          icon={<FcGoogle size={22} />}
        >
          Continue with Google
        </AnchorButton>
        <div className="divider text-xs text-base-content/65">first time here?</div>
        <Typography variant="body2" className="text-center text-base-content/70">
          After signing in you&apos;ll choose whether you&apos;re a student or a professor. Professor accounts are verified by an administrator.
        </Typography>
      </div>
    </AuthShell>
  );
}
