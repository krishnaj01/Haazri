import { HiOutlineCheckBadge, HiOutlineSignal, HiOutlineXCircle } from 'react-icons/hi2';

import { StatCard } from '@/components/ui';
import type { AttendanceCounts } from '@/types/api';
import { cn } from '@/utils/cn';

export function LiveCountBoard({ counts, className }: { counts: AttendanceCounts; className?: string }) {
  return (
    <div className={cn('grid grid-cols-1 gap-3 sm:grid-cols-3', className)}>
      <StatCard label="Checked in" value={counts.temporary} icon={HiOutlineSignal} tone="warning" hint="Awaiting final scan" />
      <StatCard label="Confirmed" value={counts.confirmed} icon={HiOutlineCheckBadge} tone="success" hint="Present" />
      <StatCard label="Incomplete" value={counts.expired} icon={HiOutlineXCircle} tone="danger" hint="Missed final scan" />
    </div>
  );
}
