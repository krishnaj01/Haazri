import { Avatar, Text } from '@/components/ui';

interface UserCellProps {
  name: string;
  email: string;
  avatarUrl?: string | null;
}

export function UserCell({ name, email, avatarUrl }: UserCellProps) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Avatar name={name} src={avatarUrl} size="sm" />
      <div className="min-w-0">
        <Text weight="medium" className="truncate">
          {name}
        </Text>
        <Text tone="muted" size="xs" className="truncate">
          {email}
        </Text>
      </div>
    </div>
  );
}
