import React from 'react';
import { useLocation } from 'react-router-dom';

import { Wordmark } from '@/components/BrandLogo';
import { ThemeToggle } from '@/components/ThemeToggle';
import { Avatar } from '@/components/ui/Avatar';
import { Breadcrumbs } from '@/components/ui/Breadcrumbs';
import { Button } from '@/components/ui/Button';
import { breadcrumbsFor, NAVIGATION } from '@/config/navigation';
import { useAuthStore } from '@/store';
import { getIconComponent, titleCase } from '@/utils';

interface PrivateNavbarProps {
  onOpenMenu?: () => void;
}

/** Who is signed in (name, role, Google photo). Sign-out lives in the sidebar. */
const UserBadge: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  if (!user) return null;
  return (
    <div className="flex items-center gap-3 px-2" title={user.email}>
      <span className="hidden max-w-64 text-right leading-tight sm:block">
        <span className="block truncate text-sm font-medium">{user.name}</span>
        <span className="block text-xs text-base-content/60">{user.role ? titleCase(user.role) : ''}</span>
      </span>
      <Avatar src={user.avatar_url ?? undefined} alt={user.name} size="sm" placeholder={user.name.slice(0, 2).toUpperCase()} />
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
        <Wordmark size={32} tagline={false} className="lg:hidden" />
        <Breadcrumbs items={crumbs} className="hidden lg:block" />
      </div>
      <ThemeToggle />
      <UserBadge />
    </header>
  );
};
