import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';

import { PrivateNavbar } from '@/components/PrivateNavbar';
import { Sidebar } from '@/components/Sidebar';

const COLLAPSED_KEY = 'attendance-sidebar-collapsed';

const readCollapsed = () => {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === 'true';
  } catch {
    return false;
  }
};

/** App shell: role sidebar (collapsible on desktop, drawer on mobile), top bar, scrolling page. */
export const PrivateLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { pathname } = useLocation();

  const toggleCollapsed = () =>
    setCollapsed((c) => {
      try {
        localStorage.setItem(COLLAPSED_KEY, String(!c));
      } catch {
        /* ignore */
      }
      return !c;
    });

  useEffect(() => {
    document.getElementById('app-main')?.scrollTo({ top: 0 });
  }, [pathname]);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setDrawerOpen(false);
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [drawerOpen]);

  return (
    <div className="flex h-dvh overflow-hidden bg-base-100">
      <Sidebar className="hidden lg:flex" collapsed={collapsed} onToggleCollapse={toggleCollapsed} />

      <div
        aria-hidden={!drawerOpen}
        className={`fixed inset-0 z-40 bg-black/45 transition-opacity duration-300 lg:hidden ${drawerOpen ? 'opacity-100' : 'pointer-events-none opacity-0'}`}
        onClick={() => setDrawerOpen(false)}
      />
      <div
        className={`fixed inset-y-0 left-0 z-50 transition-transform duration-300 ease-out lg:hidden ${drawerOpen ? 'translate-x-0' : '-translate-x-full'}`}
      >
        <Sidebar className="shadow-xl" onClose={() => setDrawerOpen(false)} />
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <PrivateNavbar onOpenMenu={() => setDrawerOpen(true)} />
        <main id="app-main" className="flex-1 overflow-y-auto overscroll-contain">
          <div className="mx-auto w-full max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
};
