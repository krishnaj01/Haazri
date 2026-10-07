import { HiOutlineShieldCheck } from 'react-icons/hi2';
import { useSearchParams } from 'react-router';

import { GoogleSignInButton } from '@/components/domain/GoogleSignInButton';
import { AuthLayout } from '@/components/layout/AuthLayout';
import { Callout, Stack, Text } from '@/components/ui';
import { env } from '@/config/env';
import { messageFor } from '@/utils/errors';

export default function LoginPage() {
  const [params] = useSearchParams();
  const error = params.get('error');
  const next = params.get('next') ?? '/';

  return (
    <AuthLayout
      title="Welcome back"
      description="Mark attendance with a quick scan and your fingerprint — no app to install."
      footer={
        <Text tone="subtle" size="xs" className="flex items-center justify-center gap-1.5">
          <HiOutlineShieldCheck aria-hidden className="size-4" /> Only @{env.collegeDomain} accounts can sign in.
        </Text>
      }
    >
      <Stack gap="md">
        {error && <Callout tone="danger">{messageFor(error)}</Callout>}
        <GoogleSignInButton next={next} />
        <Text tone="muted" size="xs" className="text-center">
          First time here? You&apos;ll choose whether you&apos;re a student or a professor after signing in.
        </Text>
      </Stack>
    </AuthLayout>
  );
}
