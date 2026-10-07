import { HiOutlineDocumentMagnifyingGlass } from 'react-icons/hi2';

import { Badge, DataTable, Text, type Column, type Tone } from '@/components/ui';
import type { AuditEvent } from '@/types/api';
import { formatDateTime, titleCase } from '@/utils/format';

const toneFor = (type: string): Tone =>
  /REJECT|DENIED|REVOKED|SUSPEND|CLONE|REUSE|EXPIRED/.test(type)
    ? 'danger'
    : /CONFIRMED|APPROVED|REGISTERED|ACCEPTED/.test(type)
      ? 'success'
      : /REQUESTED|WINDOW|FINAL/.test(type)
        ? 'warning'
        : 'neutral';

const COLUMNS: Column<AuditEvent>[] = [
  { key: 'ts', header: 'When', cell: (e) => <Text size="xs" mono>{formatDateTime(e.ts)}</Text> },
  { key: 'event', header: 'Event', cell: (e) => <Badge tone={toneFor(e.event_type)}>{titleCase(e.event_type)}</Badge> },
  {
    key: 'actor',
    header: 'Actor',
    hideOnMobile: true,
    cell: (e) => (
      <div>
        <Text size="xs" mono className="truncate">
          {e.actor_id?.slice(0, 8) ?? 'system'}
        </Text>
        <Text tone="muted" size="xs">
          {e.actor_role ? titleCase(e.actor_role) : '—'}
        </Text>
      </div>
    ),
  },
  { key: 'service', header: 'Service', hideOnMobile: true, cell: (e) => <Text tone="muted" size="xs">{e.service}</Text> },
  {
    key: 'details',
    header: 'Details',
    cell: (e) => (
      <Text size="xs" mono tone="muted" className="max-w-xs truncate" title={JSON.stringify(e.metadata)}>
        {Object.entries(e.metadata)
          .filter(([, v]) => v !== null && v !== '')
          .map(([k, v]) => `${k}=${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
          .join(' ') || '—'}
      </Text>
    ),
  },
];

export function AuditLogTable({ rows, loading }: { rows: AuditEvent[] | undefined; loading?: boolean }) {
  return (
    <DataTable
      caption="Audit log"
      columns={COLUMNS}
      rows={rows}
      rowKey={(e) => e.id}
      loading={loading}
      empty={{ icon: HiOutlineDocumentMagnifyingGlass, title: 'No matching events' }}
    />
  );
}
