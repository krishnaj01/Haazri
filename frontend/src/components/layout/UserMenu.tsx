import { HiOutlineArrowRightOnRectangle, HiOutlineUserCircle } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { RoleBadge } from '@/components/domain/StatusBadges';
import { Avatar, Menu, Text } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useLogoutMutation } from '@/services/api/endpoints/auth';

export function UserMenu() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [logout] = useLogoutMutation();
  if (!user) return null;

  return (
    <Menu
      header={
        <div className="flex flex-col gap-1">
          <Text weight="semibold">{user.name}</Text>
          <Text tone="muted" size="xs" className="truncate">
            {user.email}
          </Text>
          {user.role && <RoleBadge role={user.role} className="mt-1 self-start" />}
        </div>
      }
      items={[
        ...(user.role === 'STUDENT'
          ? [{ label: 'My device', icon: HiOutlineUserCircle, onSelect: () => navigate('/student/device') }]
          : []),
        {
          label: 'Sign out',
          icon: HiOutlineArrowRightOnRectangle,
          tone: 'danger' as const,
          onSelect: () => void logout().finally(() => navigate('/login', { replace: true })),
        },
      ]}
      trigger={({ toggle, open }) => (
        <span
          role="button"
          tabIndex={0}
          aria-haspopup="menu"
          aria-expanded={open}
          aria-label="Account menu"
          onClick={toggle}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && toggle()}
          className="flex cursor-pointer items-center rounded-pill focus-visible:shadow-glow"
        >
          <Avatar name={user.name} src={user.avatar_url} size="sm" />
        </span>
      )}
    />
  );
}
