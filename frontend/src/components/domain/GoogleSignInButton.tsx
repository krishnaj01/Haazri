import { FcGoogle } from 'react-icons/fc';

import { AnchorButton } from '@/components/ui';
import { env } from '@/config/env';

/** Full-page redirect into the backend's Google OIDC flow (domain restricted server-side). */
export function GoogleSignInButton({ next = '/' }: { next?: string }) {
  const href = `${env.apiBase}/auth/google/login?next=${encodeURIComponent(next)}`;
  return (
    <AnchorButton href={href} variant="secondary" size="lg" fullWidth icon={FcGoogle}>
      Continue with Google
    </AnchorButton>
  );
}
