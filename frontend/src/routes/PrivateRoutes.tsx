import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { FullPageLoader } from '@/components/FullPageLoader';
import { homePathFor } from '@/config/navigation';
import { useAuthStore } from '@/store';
import type { Role, UserStatus } from '@/types';

/** Signed-in users only; remembers where they were headed. */
export const PrivateRoute: React.FC<{ children?: React.ReactNode }> = ({ children }) => {
  const status = useAuthStore((s) => s.status);
  const location = useLocation();
  if (status === 'idle' || status === 'loading') return <FullPageLoader text="Signing you in…" />;
  if (status === 'anonymous') {
    return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  }
  return <>{children ?? <Outlet />}</>;
};

/** Restrict to account statuses (e.g. the onboarding page only for ONBOARDING users). */
export const StatusRoute: React.FC<{ allow: UserStatus[] }> = ({ allow }) => {
  const user = useAuthStore((s) => s.user);
  if (!user) return null;
  return allow.includes(user.status) ? <Outlet /> : <Navigate to={homePathFor(user)} replace />;
};

/** Active users with one of the given roles. */
export const RoleRoute: React.FC<{ roles: Role[] }> = ({ roles }) => {
  const user = useAuthStore((s) => s.user);
  if (!user) return null;
  if (user.status !== 'ACTIVE') return <Navigate to={homePathFor(user)} replace />;
  return user.role && roles.includes(user.role) ? <Outlet /> : <Navigate to="/403" replace />;
};

export const HomeRedirect: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  return <Navigate to={homePathFor(user)} replace />;
};
