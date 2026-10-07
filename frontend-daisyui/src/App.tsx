import { useEffect, useState } from 'react';

import { SplashScreen } from '@/components/SplashScreen';
import { AppRoutes } from '@/routes';
import { useAuthStore } from '@/store';

const SPLASH_KEY = 'attendance-splash-seen';

const splashSeen = () => {
  try {
    return localStorage.getItem(SPLASH_KEY) === 'true';
  } catch {
    return true;
  }
};

function App() {
  const [showSplash, setShowSplash] = useState(() => !splashSeen());
  const bootstrap = useAuthStore((s) => s.bootstrap);

  // Exchange the refresh cookie for a session while the splash (if any) plays.
  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  if (showSplash) {
    return (
      <SplashScreen
        duration={2500}
        onComplete={() => {
          try {
            localStorage.setItem(SPLASH_KEY, 'true');
          } catch {
            /* ignore */
          }
          setShowSplash(false);
        }}
      />
    );
  }
  return (
    <div className="max-w-screen animate-fade-in overflow-x-hidden">
      <AppRoutes />
    </div>
  );
}

export default App;
