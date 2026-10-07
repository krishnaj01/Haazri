import { useState } from 'react';

import { cn } from '@/utils/cn';
import { initials } from '@/utils/format';

const SIZES = { sm: 'size-8 text-xs', md: 'size-10 text-sm', lg: 'size-14 text-lg' } as const;

interface AvatarProps {
  name: string;
  src?: string | null;
  size?: keyof typeof SIZES;
  className?: string;
}

export function Avatar({ name, src, size = 'md', className }: AvatarProps) {
  const [failed, setFailed] = useState(false);
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center overflow-hidden rounded-pill bg-primary-soft font-semibold text-primary-soft-fg',
        SIZES[size],
        className,
      )}
    >
      {src && !failed ? (
        <img src={src} alt="" referrerPolicy="no-referrer" className="size-full object-cover" onError={() => setFailed(true)} />
      ) : (
        initials(name) || '?'
      )}
    </span>
  );
}
