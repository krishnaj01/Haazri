import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { BrandLogo, Wordmark } from '@/components/BrandLogo';
import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { Tooltip } from '@/components/ui/Tooltip';
import { activeNavItem, NAVIGATION, type NavItem } from '@/config/navigation';
import { useNavBadges } from '@/hooks/useNavBadges';
import { useAuthStore, useToastStore } from '@/store';
import { cn, getIconComponent } from '@/utils';

interface SidebarProps {
  className?: string;
  /** Icon-only rail (desktop). */
  collapsed?: boolean;
  onToggleCollapse?: () => void;
  /** Mobile drawer: show a close button and close after navigating. */
  onClose?: () => void;
}

/** Role menu (config/navigation.ts). */
export const Sidebar: React.FC<SidebarProps> = ({ className = '', collapsed = false, onToggleCollapse, onClose }) => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const user = useAuthStore((s) => s.user);
  const badges = useNavBadges(user?.role ?? null);
  const items = user?.role ? NAVIGATION[user.role] : [];
  const activeId = activeNavItem(items, pathname)?.id;
  const logout = useAuthStore((s) => s.logout);
  const { addToast } = useToastStore();

  const signOut = async () => {
    await logout().catch(() => undefined);
    addToast({ message: 'Signed out', variant: 'info' });
    navigate('/login', { replace: true });
  };

  const go = (item: NavItem) => {
    navigate(item.href);
    onClose?.();
  };

  const renderItem = (item: NavItem) => {
    const active = item.id === activeId;
    const badge = item.badgeKey ? badges[item.badgeKey] : undefined;
    return (
      <Tooltip key={item.id} tip={item.label} position="right" disabled={!collapsed}>
        <div
          role="link"
          tabIndex={0}
          aria-label={item.label}
          aria-current={active ? 'page' : undefined}
          className={cn(
            'relative flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 transition-colors duration-150',
            collapsed && 'justify-center px-0',
            active ? 'bg-primary text-primary-content' : 'text-base-content/80 hover:bg-base-200 hover:text-base-content',
          )}
          onClick={() => go(item)}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && go(item)}
        >
          {getIconComponent(item.icon, 18, 'shrink-0')}
          {!collapsed && (
            <Typography variant="body2" className="flex-1 truncate font-medium" component="span">
              {item.label}
            </Typography>
          )}
          {badge ? (
            collapsed ? (
              <span className="absolute top-1 right-2 h-2 w-2 rounded-full bg-error" aria-label={`${badge} pending`} />
            ) : (
              <span className="badge badge-error badge-sm">{badge}</span>
            )
          ) : null}
        </div>
      </Tooltip>
    );
  };

  return (
    <aside
      className={cn(
        'flex h-full flex-col border-r border-base-300 bg-base-100 transition-[width] duration-300 ease-in-out',
        collapsed ? 'w-16' : 'w-64',
        className,
      )}
    >
      <div className={cn('flex h-16 shrink-0 items-center border-b border-base-300', collapsed ? 'justify-center' : 'justify-between px-4')}>
        {collapsed ? <BrandLogo size={34} /> : <Wordmark size={40} />}
        {onClose && <Button variant="ghost" circle size="sm" aria-label="Close menu" icon={getIconComponent('X', 16)} onClick={onClose} />}
      </div>

      <nav aria-label="Main" className="flex-1 overflow-y-auto overflow-x-hidden p-2">
        {items.map((item, idx) => {
          const heading = item.section && item.section !== items[idx - 1]?.section ? item.section : null;
          return (
            <React.Fragment key={item.id}>
              {heading &&
                (collapsed ? (
                  <div className="mx-3 my-2 border-t border-base-300" />
                ) : (
                  <Typography variant="caption" className="mt-4 mb-1 px-3 font-semibold tracking-wide text-base-content/50 uppercase" component="div">
                    {heading}
                  </Typography>
                ))}
              <div className="py-0.5">{renderItem(item)}</div>
            </React.Fragment>
          );
        })}
      </nav>

      <div className={cn('flex shrink-0 flex-col gap-1 border-t border-base-300 p-2', collapsed && 'items-center')}>
        <Tooltip tip="Sign out" position="right" disabled={!collapsed}>
          <Button
            variant="ghost"
            size="sm"
            square={collapsed}
            block={!collapsed}
            aria-label="Sign out"
            className={cn('text-error hover:bg-error/10', !collapsed && 'justify-start gap-3 px-3 font-normal')}
            icon={getIconComponent('LogOut', 16)}
            onClick={() => void signOut()}
          >
            {!collapsed && 'Sign out'}
          </Button>
        </Tooltip>
        {onToggleCollapse && (
          <Tooltip tip={collapsed ? 'Expand menu' : 'Collapse menu'} position="right" disabled={!collapsed}>
            <Button
              variant="ghost"
              size="sm"
              square={collapsed}
              block={!collapsed}
              aria-label={collapsed ? 'Expand menu' : 'Collapse menu'}
              className={collapsed ? '' : 'justify-start gap-3 px-3 font-normal text-base-content/70'}
              icon={getIconComponent(collapsed ? 'ChevronRight' : 'ChevronLeft', 16)}
              onClick={onToggleCollapse}
            >
              {!collapsed && 'Collapse menu'}
            </Button>
          </Tooltip>
        )}
      </div>
    </aside>
  );
};
