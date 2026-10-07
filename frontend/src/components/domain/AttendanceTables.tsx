import { HiOutlineClock, HiOutlineUserGroup } from 'react-icons/hi2';

import { AttendanceStatusBadge } from '@/components/domain/StatusBadges';
import { UserCell } from '@/components/domain/UserCell';
import { DataTable, Text, type Column } from '@/components/ui';
import type { MyAttendance, SessionRosterRow } from '@/types/api';
import { formatDate, formatTime } from '@/utils/format';

const MY_COLUMNS: Column<MyAttendance>[] = [
  {
    key: 'course',
    header: 'Lecture',
    cell: (r) => (
      <div>
        <Text weight="medium">{r.session?.course_code ?? '—'}</Text>
        <Text tone="muted" size="xs">
          {r.session?.course_name}
        </Text>
      </div>
    ),
  },
  { key: 'date', header: 'Date', cell: (r) => formatDate(r.started_at) },
  { key: 'in', header: 'Checked in', cell: (r) => formatTime(r.start_scanned_at), hideOnMobile: true },
  { key: 'out', header: 'Final check', cell: (r) => formatTime(r.final_scanned_at), hideOnMobile: true },
  { key: 'status', header: 'Status', align: 'right', cell: (r) => <AttendanceStatusBadge status={r.status} /> },
];

export function MyAttendanceTable({ rows, loading }: { rows: MyAttendance[] | undefined; loading?: boolean }) {
  return (
    <DataTable
      caption="My attendance"
      columns={MY_COLUMNS}
      rows={rows}
      rowKey={(r) => r.id}
      loading={loading}
      empty={{ icon: HiOutlineClock, title: 'No attendance yet', description: 'Scan the QR in your next lecture.' }}
    />
  );
}

const ROSTER_COLUMNS: Column<SessionRosterRow>[] = [
  {
    key: 'student',
    header: 'Student',
    cell: (r) => <UserCell name={r.student?.name ?? 'Unknown'} email={r.student?.email ?? r.student_id} />,
  },
  { key: 'in', header: 'Checked in', cell: (r) => formatTime(r.start_scanned_at), hideOnMobile: true },
  { key: 'out', header: 'Final check', cell: (r) => formatTime(r.final_scanned_at), hideOnMobile: true },
  { key: 'status', header: 'Status', align: 'right', cell: (r) => <AttendanceStatusBadge status={r.status} /> },
];

export function RosterTable({ rows, loading }: { rows: SessionRosterRow[] | undefined; loading?: boolean }) {
  return (
    <DataTable
      caption="Lecture roster"
      columns={ROSTER_COLUMNS}
      rows={rows}
      rowKey={(r) => r.id}
      loading={loading}
      empty={{ icon: HiOutlineUserGroup, title: 'No scans yet', description: 'Students appear here as they check in.' }}
    />
  );
}
