import { NavLink } from 'react-router';

import { BrandMark } from '@/components/layout/BrandMark';
import { NAVIGATION, type NavItem } from '@/config/navigation';
import type { Role } from '@/types/domain';
import { cn } from '@/utils/cn';

interface SidebarProps {
  role: Role;
  badges?: Partial<Record<NonNullable<NavItem['badgeKey']>, number>>;
  onNavigate?: () => void;
}

export function Sidebar({ role, badges = {}, onNavigate }: SidebarProps) {
  return (
    <div className="flex h-full flex-col gap-6 p-4">
      <div className="px-2 pt-1">
        <BrandMark />
      </div>
      <nav aria-label="Main" className="flex flex-col gap-1">
        {NAVIGATION[role].map(({ to, label, icon: Icon, end, badgeKey }) => {
          const count = badgeKey ? badges[badgeKey] : undefined;
          return (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-control px-3 py-2.5 text-sm font-medium transition-colors',
                  isActive ? 'bg-primary-soft text-primary-soft-fg' : 'text-fg-muted hover:bg-surface-hover hover:text-fg',
                )
              }
            >
              <Icon aria-hidden className="size-5 shrink-0" />
              <span className="flex-1">{label}</span>
              {count ? (
                <span className="rounded-pill bg-danger px-1.5 py-px text-2xs font-semibold text-white tabular">{count}</span>
              ) : null}
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
