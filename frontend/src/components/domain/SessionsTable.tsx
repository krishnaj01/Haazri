import { HiOutlinePresentationChartLine } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { SessionStatusBadge } from '@/components/domain/StatusBadges';
import { DataTable, Text, type Column } from '@/components/ui';
import type { LectureSession } from '@/types/api';
import { formatDate, formatTime } from '@/utils/format';

const COLUMNS: Column<LectureSession>[] = [
  {
    key: 'course',
    header: 'Course',
    cell: (s) => (
      <div>
        <Text weight="medium">{s.course_code}</Text>
        <Text tone="muted" size="xs">
          {s.course_name}
        </Text>
      </div>
    ),
  },
  { key: 'date', header: 'Date', cell: (s) => formatDate(s.started_at ?? s.created_at) },
  {
    key: 'time',
    header: 'Time',
    hideOnMobile: true,
    cell: (s) => (s.started_at ? `${formatTime(s.started_at)} – ${formatTime(s.closed_at ?? s.ended_at, 'now')}` : '—'),
  },
  { key: 'room', header: 'Room', hideOnMobile: true, cell: (s) => s.room ?? '—' },
  { key: 'status', header: 'Status', align: 'right', cell: (s) => <SessionStatusBadge status={s.status} /> },
];

interface SessionsTableProps {
  rows: LectureSession[] | undefined;
  loading?: boolean;
  basePath: string;
}

export function SessionsTable({ rows, loading, basePath }: SessionsTableProps) {
  const navigate = useNavigate();
  return (
    <DataTable
      caption="Lectures"
      columns={COLUMNS}
      rows={rows}
      rowKey={(s) => s.id}
      loading={loading}
      onRowClick={(s) => navigate(`${basePath}/${s.id}`)}
      empty={{ icon: HiOutlinePresentationChartLine, title: 'No lectures yet', description: 'Start a lecture to see it here.' }}
    />
  );
}
