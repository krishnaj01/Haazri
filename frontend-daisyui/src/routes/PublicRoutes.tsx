import React from 'react';
import { Navigate } from 'react-router-dom';

import { FullPageLoader } from '@/components/FullPageLoader';
import { homePathFor } from '@/config/navigation';
import { useAuthStore } from '@/store';

/** Sign-in pages: signed-in users are sent to their home. */
export const PublicRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { status, user } = useAuthStore();
  if (status === 'idle' || status === 'loading') return <FullPageLoader text="Loading…" />;
  if (status === 'authenticated') return <Navigate to={homePathFor(user)} replace />;
  return <>{children}</>;
};
