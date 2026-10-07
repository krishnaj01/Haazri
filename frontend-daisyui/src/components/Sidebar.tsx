import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { BrandLogo } from '@/components/BrandLogo';
import { Typography } from '@/components/Typography';
import { Divider } from '@/components/ui/Divider';
import { Tooltip } from '@/components/ui/Tooltip';
import { NAVIGATION, type NavItem } from '@/config/navigation';
import { useNavBadges } from '@/hooks/useNavBadges';
import { useAuthStore, useToastStore } from '@/store';
import { cn, getIconComponent } from '@/utils';

interface SidebarProps {
  className?: string;
  collapsed?: boolean;
  side?: 'left' | 'right';
  onClose?: () => void;
  showToggle?: boolean;
  onToggleCollapse?: () => void;
  onNavigate?: () => void;
}

/** The template's sidebar, driven by the signed-in user's role menu (config/navigation.ts). */
export const Sidebar: React.FC<SidebarProps> = ({
  className = '',
  collapsed = false,
  side = 'left',
  onClose,
  showToggle = true,
  onToggleCollapse,
  onNavigate,
}) => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const { addToast } = useToastStore();
  const badges = useNavBadges(user?.role ?? null);
  const items = user?.role ? NAVIGATION[user.role] : [];
  const tipSide = side === 'right' ? 'left' : 'right';

  // Longest matching href wins, so /professor/sessions/123 highlights "Lectures", not "Dashboard".
  const activeId = items
    .filter((i) => pathname === i.href || pathname.startsWith(`${i.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0]?.id;

  const handleLogout = async () => {
    await logout().catch(() => undefined);
    navigate('/login', { replace: true });
    addToast({ message: 'Signed out', variant: 'info' });
  };

  const renderItem = (item: NavItem) => {
    const active = item.id === activeId;
    const badge = item.badgeKey ? badges[item.badgeKey] : undefined;
    return (
      <Tooltip key={item.id} tip={item.label} position={tipSide}>
        <div
          role="link"
          tabIndex={0}
          aria-current={active ? 'page' : undefined}
          className={cn(
            'flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 transition-all duration-200',
            collapsed ? 'w-full' : 'w-56',
            active ? 'bg-primary text-primary-content' : 'hover:bg-base-200',
          )}
          onClick={() => {
            navigate(item.href);
            onNavigate?.();
          }}
          onKeyDown={(e) => e.key === 'Enter' && navigate(item.href)}
        >
          <div className="flex w-full items-center gap-3">
            <span className={collapsed ? 'text-lg' : 'text-base'}>{getIconComponent(item.icon, 20)}</span>
            {!collapsed && (
              <Typography variant="body2" className="w-full truncate font-medium">
                {item.label}
              </Typography>
            )}
          </div>
          {!collapsed && badge ? <span className="badge badge-error badge-sm">{badge}</span> : null}
        </div>
      </Tooltip>
    );
  };

  return (
    <div
      className={cn(
        'flex h-full flex-col border-base-300 bg-base-100 transition-all duration-300 ease-in-out',
        side === 'right' ? 'border-l' : 'border-r',
        collapsed ? 'w-16' : 'w-64',
        className,
      )}
    >
      <div className="mb-2 w-full flex-shrink-0 border-b border-base-300 p-4 pb-[18px]">
        <div className="flex w-full items-center justify-between">
          {collapsed ? (
            <div className="flex w-full cursor-pointer items-center justify-center" onClick={onToggleCollapse}>
              <BrandLogo size={32} />
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <BrandLogo size={32} />
              <div className="leading-tight">
                <Typography variant="h5" className="font-courgette font-bold text-primary">
                  Attendance
                </Typography>
                <Typography variant="caption" className="text-base-content/60">
                  IIT Bhilai
                </Typography>
              </div>
            </div>
          )}
          {!collapsed && showToggle && onToggleCollapse && (
            <Tooltip tip="Collapse" position={tipSide}>
              <span
                role="button"
                tabIndex={0}
                aria-label="Collapse sidebar"
                onClick={onToggleCollapse}
                className="btn btn-square btn-ghost btn-sm transition-transform duration-200 hover:scale-110"
              >
                {getIconComponent(side === 'right' ? 'ChevronRight' : 'ChevronLeft', 16)}
              </span>
            </Tooltip>
          )}
          {onClose && (
            <span role="button" tabIndex={0} aria-label="Close sidebar" onClick={onClose} className="btn btn-circle btn-ghost btn-sm">
              {getIconComponent('X', 16)}
            </span>
          )}
        </div>
      </div>

      <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto p-2">
        {items.map((item, idx) => (
          <React.Fragment key={item.id}>
            {renderItem(item)}
            {idx !== items.length - 1 && <Divider className="mx-2 my-0" />}
          </React.Fragment>
        ))}
      </nav>

      <div className="w-full flex-shrink-0 border-t border-base-300 p-2">
        <Tooltip tip="Sign out" position={tipSide}>
          <div
            role="button"
            tabIndex={0}
            onClick={handleLogout}
            className={cn(
              'flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 transition-all duration-200 hover:bg-error hover:text-error-content',
              collapsed ? 'w-full' : 'w-56',
            )}
          >
            {getIconComponent('LogOut', 16)}
            {!collapsed && (
              <Typography variant="body2" className="font-medium">
                Sign out
              </Typography>
            )}
          </div>
        </Tooltip>
      </div>
    </div>
  );
};
