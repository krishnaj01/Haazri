import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { BrandLogo } from '@/components/BrandLogo';
import { ThemeToggle } from '@/components/ThemeToggle';
import { Typography } from '@/components/Typography';
import { Avatar } from '@/components/ui/Avatar';
import { Breadcrumbs } from '@/components/ui/Breadcrumbs';
import { Button } from '@/components/ui/Button';
import { breadcrumbsFor, NAVIGATION } from '@/config/navigation';
import { useAuthStore, useToastStore } from '@/store';
import { getIconComponent, titleCase } from '@/utils';

interface PrivateNavbarProps {
  onOpenMenu?: () => void;
}

const UserMenu: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const { addToast } = useToastStore();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!user) return null;
  const initials = user.name.slice(0, 2).toUpperCase();
  const details: [string, string][] = [
    ['Role', user.role ? titleCase(user.role) : 'Not chosen'],
    ['Status', titleCase(user.status)],
    ...(user.role === 'STUDENT'
      ? ([
          ['Attendance device', user.has_active_device ? 'Registered' : 'Not registered'],
          ['Devices used', String(user.devices_used)],
        ] as [string, string][])
      : []),
  ];

  const signOut = async () => {
    setOpen(false);
    await logout().catch(() => undefined);
    addToast({ message: 'Signed out', variant: 'info' });
    navigate('/login', { replace: true });
  };

  return (
    <div ref={ref} className="relative">
      <Button
        variant="ghost"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Account"
        className="h-auto min-h-0 gap-3 px-2 py-1 font-normal"
        onClick={() => setOpen((o) => !o)}
      >
        <span className="hidden max-w-64 text-right leading-tight sm:block">
          <span className="block truncate text-sm font-medium">{user.name}</span>
          <span className="block text-xs text-base-content/60">{user.role ? titleCase(user.role) : ''}</span>
        </span>
        <Avatar src={user.avatar_url ?? undefined} alt={user.name} size="sm" placeholder={initials} />
      </Button>
      {open && (
        <div role="menu" className="absolute top-full right-0 z-50 mt-2 w-72 rounded-box border border-base-300 bg-base-100 p-4 shadow-xl">
          <div className="flex items-center gap-3">
            <Avatar src={user.avatar_url ?? undefined} alt={user.name} size="md" placeholder={initials} />
            <div className="min-w-0">
              <Typography variant="body2" className="truncate font-semibold">
                {user.name}
              </Typography>
              <Typography variant="caption" className="block truncate text-base-content/60">
                {user.email}
              </Typography>
            </div>
          </div>
          <dl className="mt-4 space-y-1.5 border-t border-base-300 pt-3 text-sm">
            {details.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3">
                <dt className="text-base-content/60">{k}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
          </dl>
          <Button variant="error" outline size="sm" block className="mt-4" icon={getIconComponent('LogOut', 16)} onClick={() => void signOut()}>
            Sign out
          </Button>
        </div>
      )}
    </div>
  );
};

/** Top bar: breadcrumbs (desktop) or brand (mobile), theme toggle and the account menu. */
export const PrivateNavbar: React.FC<PrivateNavbarProps> = ({ onOpenMenu }) => {
  const { pathname } = useLocation();
  const role = useAuthStore((s) => s.user?.role);
  const crumbs = role ? breadcrumbsFor(NAVIGATION[role], pathname) : [];

  return (
    <header className="flex h-16 shrink-0 items-center gap-2 border-b border-base-300 bg-base-100 px-3 sm:px-6">
      <Button variant="ghost" square size="sm" className="lg:hidden" aria-label="Open menu" icon={getIconComponent('Menu', 20)} onClick={onOpenMenu} />
      <div className="flex min-w-0 flex-1 items-center gap-2">
        <div className="flex items-center gap-2 lg:hidden">
          <BrandLogo size={24} />
          <Typography variant="h6" className="font-courgette font-bold text-primary">
            Attendance
          </Typography>
        </div>
        <Breadcrumbs items={crumbs} className="hidden lg:block" />
      </div>
      <ThemeToggle />
      <UserMenu />
    </header>
  );
};
