import React from 'react';
import { useNavigate } from 'react-router-dom';

import { AttendanceStatusBadge, SessionStatusBadge } from '@/components/attendance/StatusBadges';
import { UserCell } from '@/components/attendance/UserCell';
import { InfinityTable, type ColumnConfig } from '@/components/customComponents/InfinityTable';
import { Typography } from '@/components/Typography';
import { term, termLc } from '@/config/institution';
import type { AuditEvent, LectureSession, MyAttendance, Page, SessionRosterRow } from '@/types';
import { Badge } from '@/components/ui/Badge';
import { formatDate, formatDateTime, formatTime, titleCase } from '@/utils';

/** Check-in time, or who added the record when it wasn't scanned. */
const checkedIn = (r: { source: 'SCAN' | 'MANUAL'; start_scanned_at: string | null }) =>
  r.source === 'MANUAL' || !r.start_scanned_at ? <span className="text-base-content/70">Added by {termLc('professor')}</span> : formatTime(r.start_scanned_at);

const statusCell = (r: { status: MyAttendance['status']; marked_by: string | null }) => (
  <span className="inline-flex items-center gap-1">
    {r.marked_by && (
      <Badge size="sm" variant="ghost" outline>
        Manual
      </Badge>
    )}
    <AttendanceStatusBadge status={r.status} />
  </span>
);

/** Pagination props for InfinityTable from an API page. */
export const pageProps = (page: Page<unknown> | undefined, onPageChange: (p: number) => void) =>
  page && page.pages > 1
    ? { currentPage: page.page, totalPages: page.pages, pageSize: page.size, totalItems: page.total, onPageChange }
    : undefined;

const twoLine = (top: React.ReactNode, bottom: React.ReactNode) => (
  <div>
    <Typography variant="body2" className="font-medium">
      {top}
    </Typography>
    <Typography variant="caption" className="text-base-content/70">
      {bottom}
    </Typography>
  </div>
);

interface TableProps<T> {
  rows: T[] | undefined;
  loading?: boolean;
  title?: string;
  pagination?: ReturnType<typeof pageProps>;
  headerActions?: React.ReactNode;
  emptyTitle?: string;
  emptyDescription?: string;
}

const MY_COLUMNS: ColumnConfig<MyAttendance>[] = [
  { key: 'course', header: 'Lecture', customRender: (_v, r) => twoLine(r.session?.course_code ?? '—', r.session?.course_name) },
  { key: 'started_at', header: 'Date', customRender: (_v, r) => formatDate(r.started_at) },
  { key: 'start_scanned_at', header: 'Checked in', className: 'hidden md:table-cell', customRender: (_v, r) => checkedIn(r) },
  { key: 'final_scanned_at', header: 'Final check', className: 'hidden md:table-cell', customRender: (_v, r) => formatTime(r.final_scanned_at) },
  { key: 'status', header: 'Status', align: 'right', customRender: (_v, r) => statusCell(r) },
];

export const MyAttendanceTable: React.FC<TableProps<MyAttendance>> = ({ rows, loading, title, pagination, headerActions }) => (
  <InfinityTable
    data={(rows ?? []) as MyAttendance[] & Record<string, unknown>[]}
    columns={MY_COLUMNS}
    loading={loading}
    title={title}
    pagination={pagination}
    headerActions={headerActions}
    emptyTitle="No attendance yet"
    emptyDescription="Scan the QR in your next lecture."
  />
);

const ROSTER_COLUMNS: ColumnConfig<SessionRosterRow>[] = [
  { key: 'student', get header() { return term('student'); }, customRender: (_v, r) => <UserCell name={r.student?.name ?? 'Unknown'} email={r.student?.email ?? r.student_id} avatarUrl={r.student?.avatar_url} /> },
  { key: 'start_scanned_at', header: 'Checked in', className: 'hidden md:table-cell', customRender: (_v, r) => checkedIn(r) },
  { key: 'final_scanned_at', header: 'Final check', className: 'hidden md:table-cell', customRender: (_v, r) => formatTime(r.final_scanned_at) },
  { key: 'status', header: 'Status', align: 'right', customRender: (_v, r) => statusCell(r) },
];

export const RosterTable: React.FC<TableProps<SessionRosterRow> & { onRowClick?: (row: SessionRosterRow) => void }> = ({
  rows,
  loading,
  title,
  headerActions,
  onRowClick,
}) => (
  <InfinityTable
    data={(rows ?? []) as SessionRosterRow[] & Record<string, unknown>[]}
    columns={ROSTER_COLUMNS}
    onRowClick={onRowClick}
    loading={loading}
    title={title}
    headerActions={headerActions}
    emptyTitle="No scans yet"
    emptyDescription={`${term('students')} appear here as they check in.`}
  />
);

const SESSION_COLUMNS: ColumnConfig<LectureSession>[] = [
  { key: 'course_code', header: 'Course', customRender: (_v, s) => twoLine(s.course_code, s.course_name) },
  { key: 'started_at', header: 'Date', customRender: (_v, s) => formatDate(s.started_at ?? s.created_at) },
  {
    key: 'time',
    header: 'Time',
    className: 'hidden md:table-cell',
    customRender: (_v, s) => (s.started_at ? `${formatTime(s.started_at)} – ${formatTime(s.closed_at ?? s.ended_at, 'now')}` : '—'),
  },
  { key: 'status', header: 'Status', align: 'right', customRender: (_v, s) => <SessionStatusBadge status={s.status} /> },
];

export const SessionsTable: React.FC<TableProps<LectureSession> & { basePath: string }> = ({
  rows,
  loading,
  title,
  pagination,
  headerActions,
  basePath,
  emptyTitle = 'No lectures yet',
  emptyDescription = 'Start a lecture to see it here.',
}) => {
  const navigate = useNavigate();
  return (
    <InfinityTable
      data={(rows ?? []) as LectureSession[] & Record<string, unknown>[]}
      columns={SESSION_COLUMNS}
      loading={loading}
      title={title}
      pagination={pagination}
      headerActions={headerActions}
      onRowClick={(s) => navigate(`${basePath}/${s.id}`)}
      emptyTitle={emptyTitle}
      emptyDescription={emptyDescription}
    />
  );
};

const auditVariant = (type: string) =>
  /REJECT|DENIED|REVOKED|SUSPEND|CLONE|REUSE|EXPIRED/.test(type)
    ? 'badge-error'
    : /CONFIRMED|APPROVED|REGISTERED|ACCEPTED/.test(type)
      ? 'badge-success'
      : /REQUESTED|WINDOW|FINAL/.test(type)
        ? 'badge-warning'
        : 'badge-neutral badge-outline';

// Epoch-millisecond timestamps (e.g. scanned_at) read as times; other values as-is.
const detailValue = (key: string, v: unknown) =>
  key.endsWith('_at') && typeof v === 'number' && v > 1e12
    ? formatDateTime(v)
    : typeof v === 'object'
      ? JSON.stringify(v)
      : String(v);

const AUDIT_COLUMNS: ColumnConfig<AuditEvent>[] = [
  { key: 'ts', header: 'When', customRender: (_v, e) => <span className="font-mono text-xs">{formatDateTime(e.ts)}</span> },
  { key: 'event_type', header: 'Event', customRender: (_v, e) => <span className={`badge badge-sm whitespace-nowrap ${auditVariant(e.event_type)}`}>{titleCase(e.event_type)}</span> },
  { key: 'actor', header: 'Actor', customRender: (_v, e) => twoLine(<span className="font-mono text-xs">{e.actor_id?.slice(0, 8) ?? 'system'}</span>, e.actor_role ? titleCase(e.actor_role) : '—') },
  { key: 'service', header: 'Service', className: 'hidden md:table-cell' },
  {
    key: 'metadata',
    header: 'Details',
    className: 'hidden md:table-cell',
    customRender: (_v, e) => (
      <span className="block max-w-xs truncate font-mono text-xs text-base-content/70" title={JSON.stringify(e.metadata)}>
        {Object.entries(e.metadata)
          .filter(([, v]) => v !== null && v !== '')
          .map(([k, v]) => `${k}=${detailValue(k, v)}`)
          .join(' ') || '—'}
      </span>
    ),
  },
];

export const AuditLogTable: React.FC<TableProps<AuditEvent> & { filters?: React.ComponentProps<typeof InfinityTable>['filters'] }> = ({
  rows,
  loading,
  pagination,
  filters,
}) => (
  <InfinityTable
    data={(rows ?? []) as AuditEvent[] & Record<string, unknown>[]}
    columns={AUDIT_COLUMNS}
    loading={loading}
    pagination={pagination}
    filters={filters}
    emptyTitle="No matching events"
  />
);
