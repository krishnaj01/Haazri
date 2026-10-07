import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router';

import { homePathFor, useAuth } from '@/features/auth/useAuth';
import { FullPageLoader } from '@/routes/guards';

/** Google redirects here after the backend set the refresh cookie; app bootstrap exchanges it. */
export default function AuthCallbackPage() {
  const { status, user } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();

  useEffect(() => {
    if (status === 'anonymous') navigate('/login?error=invalid_state', { replace: true });
    if (status !== 'authenticated' || !user) return;
    const home = homePathFor(user);
    const next = params.get('next');
    // Only honour `next` for fully active users (onboarding/approval come first).
    const target = user.status === 'ACTIVE' && next && next.startsWith('/') && !next.startsWith('//') && next !== '/' ? next : home;
    navigate(target, { replace: true });
  }, [status, user, params, navigate]);

  return <FullPageLoader />;
}
