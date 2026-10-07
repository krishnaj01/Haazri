import { Navigate, Outlet, useLocation } from 'react-router';

import { Spinner } from '@/components/ui';
import { homePathFor, useAuth } from '@/features/auth/useAuth';
import type { Role, UserStatus } from '@/types/domain';

export function FullPageLoader() {
  return (
    <div className="flex min-h-dvh items-center justify-center text-primary">
      <Spinner size="lg" />
    </div>
  );
}

/** Signed-in users only; remembers where they were headed. */
export function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'idle' || status === 'loading') return <FullPageLoader />;
  if (status === 'anonymous') {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <Outlet />;
}

/** Restrict to account statuses (e.g. onboarding page only for ONBOARDING users). */
export function RequireStatus({ allow }: { allow: UserStatus[] }) {
  const { user } = useAuth();
  if (!user) return null;
  return allow.includes(user.status) ? <Outlet /> : <Navigate to={homePathFor(user)} replace />;
}

/** Active users with one of the given roles. */
export function RequireRole({ roles }: { roles: Role[] }) {
  const { user } = useAuth();
  if (!user) return null;
  if (user.status !== 'ACTIVE') return <Navigate to={homePathFor(user)} replace />;
  return user.role && roles.includes(user.role) ? <Outlet /> : <Navigate to="/403" replace />;
}

/** Sign-in pages: bounce signed-in users to their home. */
export function PublicOnly() {
  const { status, user } = useAuth();
  if (status === 'idle' || status === 'loading') return <FullPageLoader />;
  return status === 'authenticated' ? <Navigate to={homePathFor(user)} replace /> : <Outlet />;
}

export function HomeRedirect() {
  const { user } = useAuth();
  return <Navigate to={homePathFor(user)} replace />;
}
