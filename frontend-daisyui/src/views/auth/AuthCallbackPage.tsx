import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { FullPageLoader } from '@/components/FullPageLoader';
import { homePathFor } from '@/config/navigation';
import { useAuthStore } from '@/store';

/** Google redirects here after the backend set the refresh cookie; app bootstrap exchanges it. */
export default function AuthCallbackPage() {
  const { status, user } = useAuthStore();
  const navigate = useNavigate();
  const [params] = useSearchParams();

  useEffect(() => {
    if (status === 'anonymous') navigate('/login?error=invalid_state', { replace: true });
    if (status !== 'authenticated' || !user) return;
    const next = params.get('next');
    // Only honour `next` for fully active users (onboarding/approval come first).
    const safe = next && next.startsWith('/') && !next.startsWith('//') && next !== '/';
    navigate(user.status === 'ACTIVE' && safe ? next : homePathFor(user), { replace: true });
  }, [status, user, params, navigate]);

  return <FullPageLoader text="Signing you in…" />;
}
