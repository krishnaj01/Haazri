import { useState } from 'react';
import { useParams } from 'react-router-dom';

import { attendanceApi, sessionsApi, type SessionTransition } from '@/api';
import { LiveCountBoard, PageHeader, ReasonModal, RosterTable, SessionStatusBadge, UserCell } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { invalidate, useApiQuery } from '@/hooks/useApiQuery';
import { useAuthStore, useToastStore } from '@/store';
import { formatDateTime, getIconComponent, toAppError, type IconName } from '@/utils';

const ACTION: Record<SessionTransition, { title: string; body: string; label: string; icon: IconName }> = {
  start: { title: 'Start this lecture?', body: 'Students can check in as soon as the QR is shown.', label: 'Start', icon: 'Play' },
  end: { title: 'Open final verification?', body: 'Students who checked in must scan the final QR within the window.', label: 'Open final check', icon: 'Power' },
  close: { title: 'Close this lecture?', body: 'No more scans will be accepted. Unconfirmed students will be marked incomplete.', label: 'Close lecture', icon: 'Power' },
};

export default function SessionDetailPage() {
  const { sessionId = '' } = useParams();
  const role = useAuthStore((s) => s.user?.role);
  const { addToast } = useToastStore();
  const base = role === 'ADMIN' ? '/admin' : '/professor';
  const { data: session } = useApiQuery(`session:${sessionId}`, () => sessionsApi.get(sessionId), { tags: ['sessions'] });
  const live = session?.status === 'ACTIVE' || session?.status === 'FINAL_VERIFICATION';
  const { data: roster, loading } = useApiQuery(`roster:${sessionId}`, () => attendanceApi.roster(sessionId), {
    tags: ['roster', 'attendance'],
    pollMs: live ? 10_000 : undefined,
  });
  const [confirm, setConfirm] = useState<SessionTransition | null>(null);
  const [busy, setBusy] = useState(false);

  if (!session) return <div className="skeleton m-6 h-96" />;
  const next: SessionTransition | null =
    session.status === 'CREATED' ? 'start' : session.status === 'ACTIVE' ? 'end' : session.status === 'FINAL_VERIFICATION' ? 'close' : null;

  return (
    <div className="p-4 sm:p-6">
      <PageHeader
        back={{ to: `${base}/sessions`, label: 'All lectures' }}
        title={`${session.course_code} · ${session.course_name}`}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <SessionStatusBadge status={session.status} />
            <Badge size="sm" variant="ghost">{session.semester_name}</Badge>
            <Badge size="sm" variant={session.open_to_all ? 'warning' : 'ghost'} outline>
              {session.open_to_all ? 'Open to all students' : 'Enrolled students only'}
            </Badge>
          </span>
        }
        actions={
          <>
            {live && role === 'PROFESSOR' && (
              <LinkButton to={`/professor/sessions/${session.id}/live`} icon={getIconComponent('Radio', 16)}>
                Live screen
              </LinkButton>
            )}
            {next && (
              <Button variant={next === 'close' ? 'error' : 'neutral'} outline={next !== 'close'} icon={getIconComponent(ACTION[next].icon, 16)} onClick={() => setConfirm(next)}>
                {ACTION[next].label}
              </Button>
            )}
            <Button
              variant="neutral"
              outline
              icon={getIconComponent('Download', 16)}
              disabled={!roster?.records.length && !roster?.absent.length}
              onClick={() => attendanceApi.exportCsv(sessionId).catch((e) => addToast({ message: toAppError(e).message, variant: 'error' }))}
            >
              Export CSV
            </Button>
          </>
        }
      />
      <Card bordered className="mb-6 shadow-sm">
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {[
            ['Started', formatDateTime(session.started_at)],
            ['Final check opened', formatDateTime(session.ended_at)],
            ['Closed', formatDateTime(session.closed_at)],
          ].map(([label, value]) => (
            <div key={label}>
              <Typography variant="caption" className="text-base-content/60">
                {label}
              </Typography>
              <Typography variant="body2" className="font-medium">
                {value}
              </Typography>
            </div>
          ))}
        </CardBody>
      </Card>
      {roster && (
        <div className="mb-6">
          <LiveCountBoard counts={roster.counts} />
        </div>
      )}
      <RosterTable title="Roster" rows={roster?.records} loading={loading} />
      {roster && roster.absent.length > 0 && (
        <Card bordered className="mt-6 shadow-sm">
          <CardBody>
            <Typography variant="body2" className="font-semibold">
              Enrolled but not checked in ({roster.absent.length})
            </Typography>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {roster.absent.map((p) => (
                <UserCell key={p.id} name={p.name} email={p.email} avatarUrl={p.avatar_url} />
              ))}
            </div>
          </CardBody>
        </Card>
      )}
      <ReasonModal
        isOpen={Boolean(confirm)}
        onClose={() => setConfirm(null)}
        loading={busy}
        title={confirm ? ACTION[confirm].title : ''}
        message={confirm ? ACTION[confirm].body : ''}
        confirmText={confirm ? ACTION[confirm].label : ''}
        variant={confirm === 'close' ? 'error' : 'primary'}
        onConfirm={async () => {
          if (!confirm) return;
          setBusy(true);
          try {
            await sessionsApi.transition(sessionId, confirm);
            invalidate('sessions', 'roster');
            addToast({ message: 'Lecture updated', variant: 'success' });
            setConfirm(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          } finally {
            setBusy(false);
          }
        }}
      />
    </div>
  );
}
