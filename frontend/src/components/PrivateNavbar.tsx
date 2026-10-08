import React from 'react';
import { useLocation } from 'react-router-dom';

import { Typography } from '@/components/Typography';
import { Avatar } from '@/components/ui/Avatar';
import { Breadcrumbs } from '@/components/ui/Breadcrumbs';
import { NAVIGATION } from '@/config/navigation';
import { useAuthStore } from '@/store';
import { getIconComponent } from '@/utils';

interface PrivateNavbarProps {
  onToggleSidebar?: () => void;
  className?: string;
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-/i;

function breadcrumbsFor(pathname: string) {
  const segments = pathname.split('/').filter(Boolean);
  return segments.map((seg, idx) => ({
    label: UUID.test(seg) ? 'Details' : seg.replace(/[-_]/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase()),
    href: '/' + segments.slice(0, idx + 1).join('/'),
    current: idx === segments.length - 1,
  }));
}

/** The template's top bar: page title + breadcrumbs, with the signed-in user on the right. */
export const PrivateNavbar: React.FC<PrivateNavbarProps> = ({ onToggleSidebar, className = '' }) => {
  const { pathname } = useLocation();
  const user = useAuthStore((s) => s.user);
  const items = user?.role ? NAVIGATION[user.role] : [];
  const title =
    items.filter((i) => pathname === i.href || pathname.startsWith(`${i.href}/`)).sort((a, b) => b.href.length - a.href.length)[0]
      ?.label ?? '';

  return (
    <div className={`navbar sticky top-0 z-20 min-h-16 border-b border-base-300 bg-base-100 px-4 sm:px-6 ${className}`}>
      <div className="navbar-start min-w-0 gap-1">
        <span role="button" tabIndex={0} onClick={onToggleSidebar} className="btn btn-square btn-ghost lg:hidden" aria-label="Open menu">
          {getIconComponent('AlignCenter', 16)}
        </span>
        <div className="flex min-w-0 flex-col">
          <Typography variant="h5" className="hidden max-w-sm truncate font-bold text-primary lg:block">
            {title}
          </Typography>
          <div className="hidden min-w-0 items-center lg:flex">
            <Breadcrumbs items={breadcrumbsFor(pathname)} />
          </div>
        </div>
      </div>
      <div className="navbar-center">
        <Typography variant="h4" className="font-courgette font-bold text-primary lg:hidden">
          Attendance
        </Typography>
      </div>
      <div className="navbar-end gap-3">
        {user && (
          <>
            <div className="hidden text-right sm:block">
              <Typography variant="body2" className="font-medium">
                {user.name}
              </Typography>
              <Typography variant="caption" className="text-base-content/60">
                {user.role?.toLowerCase()}
              </Typography>
            </div>
            <Avatar src={user.avatar_url ?? undefined} alt={user.name} size="sm" placeholder={user.name.slice(0, 2).toUpperCase()} />
          </>
        )}
      </div>
    </div>
  );
};
