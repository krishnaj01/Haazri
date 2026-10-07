import type { ReactNode } from 'react';
import { Provider } from 'react-redux';

import { store } from '@/app/store';
import { ToastProvider } from '@/components/ui';
import { useAuthBootstrap } from '@/features/auth/useAuth';

function AuthBootstrap({ children }: { children: ReactNode }) {
  useAuthBootstrap();
  return children;
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <Provider store={store}>
      <ToastProvider>
        <AuthBootstrap>{children}</AuthBootstrap>
      </ToastProvider>
    </Provider>
  );
}
