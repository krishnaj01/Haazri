import type { ReactNode } from 'react';
import { HiOutlineDevicePhoneMobile } from 'react-icons/hi2';

import { CredentialStatusBadge } from '@/components/domain/StatusBadges';
import { EmptyState, Text } from '@/components/ui';
import type { Credential } from '@/types/api';
import { cn } from '@/utils/cn';
import { formatDateTime, formatRelative } from '@/utils/format';

interface DeviceHistoryTimelineProps {
  history: Credential[];
  devicesUsed: number;
  actions?: (credential: Credential) => ReactNode;
}

/** Every attendance device a student has registered, newest first (revoked ones stay visible). */
export function DeviceHistoryTimeline({ history, devicesUsed, actions }: DeviceHistoryTimelineProps) {
  if (!history.length) {
    return <EmptyState icon={HiOutlineDevicePhoneMobile} title="No devices registered yet" />;
  }
  return (
    <div>
      <Text tone="muted" className="mb-4">
        <span className="font-semibold text-fg tabular">{devicesUsed}</span> device{devicesUsed === 1 ? '' : 's'} used in total
      </Text>
      <ol className="relative flex flex-col gap-4 border-l border-border pl-6">
        {history.map((c) => (
          <li key={c.id} className="relative">
            <span
              aria-hidden
              className={cn(
                'absolute top-1.5 -left-[1.95rem] size-3 rounded-pill border-2 border-surface',
                c.status === 'ACTIVE' ? 'bg-success' : 'bg-border-strong',
              )}
            />
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Text weight="semibold">{c.device_label || 'Unnamed device'}</Text>
                  <CredentialStatusBadge status={c.status} />
                  {c.backed_up && <Text as="span" tone="subtle" size="xs">synced passkey</Text>}
                </div>
                <Text tone="muted" size="xs" className="mt-1">
                  Registered {formatDateTime(c.registered_at)}
                  {c.last_used_at && ` · last used ${formatRelative(c.last_used_at)}`}
                </Text>
                {c.status === 'REVOKED' && (
                  <Text tone="muted" size="xs" className="mt-0.5">
                    Revoked {formatDateTime(c.revoked_at)}
                    {c.revocation_reason && ` — “${c.revocation_reason}”`}
                  </Text>
                )}
              </div>
              {actions?.(c)}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
