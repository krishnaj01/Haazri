import React from 'react';

import { Typography } from '@/components/Typography';
import { Avatar } from '@/components/ui/Avatar';

export const UserCell: React.FC<{ name: string; email: string; avatarUrl?: string | null }> = ({ name, email, avatarUrl }) => (
  <div className="flex min-w-0 items-center gap-3">
    <Avatar src={avatarUrl ?? undefined} alt={name} size="xs" placeholder={name.slice(0, 2).toUpperCase()} />
    <div className="max-w-[9.5rem] min-w-0 sm:max-w-xs">
      <Typography variant="body2" className="truncate font-medium">
        {name}
      </Typography>
      <Typography variant="caption" className="truncate text-base-content/60">
        {email}
      </Typography>
    </div>
  </div>
);
