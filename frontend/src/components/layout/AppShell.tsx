import { useState } from 'react';
import { HiBars3, HiXMark } from 'react-icons/hi2';
import { Outlet, useLocation } from 'react-router';

import { BrandMark } from '@/components/layout/BrandMark';
import { Sidebar } from '@/components/layout/Sidebar';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { UserMenu } from '@/components/layout/UserMenu';
import { IconButton } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useNavBadges } from '@/hooks/useNavBadges';

export function AppShell() {
  const { user } = useAuth();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { pathname } = useLocation();
  const [drawerPath, setDrawerPath] = useState(pathname);
  const badges = useNavBadges(user?.role ?? null);

  // Close the mobile drawer on navigation (incl. browser back) without an effect.
  if (pathname !== drawerPath) {
    setDrawerPath(pathname);
    setDrawerOpen(false);
  }

  if (!user?.role) return null;
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_1fr]">
      <aside className="sticky top-0 hidden h-dvh border-r border-border bg-surface lg:block">
        <Sidebar role={user.role} badges={badges} />
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div aria-hidden className="absolute inset-0 animate-fade-in bg-overlay" onClick={() => setDrawerOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 animate-slide-up border-r border-border bg-surface shadow-floating">
            <div className="absolute top-3 right-3">
              <IconButton icon={HiXMark} label="Close menu" onClick={() => setDrawerOpen(false)} />
            </div>
            <Sidebar role={user.role} badges={badges} onNavigate={() => setDrawerOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border bg-bg/80 px-4 backdrop-blur sm:px-6">
          <IconButton icon={HiBars3} label="Open menu" className="lg:hidden" onClick={() => setDrawerOpen(true)} />
          <BrandMark compact className="lg:hidden" />
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            <UserMenu />
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
