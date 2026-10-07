import { HiOutlineArrowDownTray, HiOutlineFlag, HiOutlinePlay, HiOutlineSignal, HiOutlineStopCircle } from 'react-icons/hi2';
import { useParams } from 'react-router';

import { RosterTable } from '@/components/domain/AttendanceTables';
import { LiveCountBoard } from '@/components/domain/LiveCountBoard';
import { SessionStatusBadge } from '@/components/domain/StatusBadges';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button, Card, CardHeader, ConfirmDialog, DescriptionList, LinkButton, Skeleton, useToast } from '@/components/ui';
import { useAuth } from '@/features/auth/useAuth';
import { useDisclosure } from '@/hooks/useDisclosure';
import { useSessionRosterQuery } from '@/services/api/endpoints/attendance';
import { useSessionQuery, useTransitionSessionMutation } from '@/services/api/endpoints/sessions';
import { downloadFile } from '@/utils/download';
import { toAppError } from '@/utils/errors';
import { formatDateTime } from '@/utils/format';

type Action = 'start' | 'end' | 'close';

const ACTION_COPY: Record<Action, { title: string; body: string; label: string }> = {
  start: { title: 'Start this lecture?', body: 'Students can check in as soon as the QR is shown.', label: 'Start' },
  end: { title: 'Open final verification?', body: 'Students who checked in must scan the final QR within the window.', label: 'Open final check' },
  close: { title: 'Close this lecture?', body: 'No more scans will be accepted. Students who did not confirm will be marked incomplete.', label: 'Close lecture' },
};

export default function SessionDetailPage() {
  const { sessionId = '' } = useParams();
  const { user, accessToken } = useAuth();
  const toast = useToast();
  const base = user?.role === 'ADMIN' ? '/admin' : '/professor';
  const { data: session } = useSessionQuery(sessionId);
  const live = session?.status === 'ACTIVE' || session?.status === 'FINAL_VERIFICATION';
  const { data: roster, isLoading } = useSessionRosterQuery(sessionId, { pollingInterval: live ? 10_000 : 0 });
  const [transition, { isLoading: transitioning }] = useTransitionSessionMutation();
  const confirm = useDisclosure<Action>();

  const runAction = async () => {
    if (!confirm.payload) return;
    try {
      await transition({ id: sessionId, action: confirm.payload }).unwrap();
      toast.success('Lecture updated');
      confirm.close();
    } catch (e) {
      toast.error('Action failed', toAppError(e).message);
    }
  };

  const exportCsv = () =>
    downloadFile(`/attendance/sessions/${sessionId}/export.csv`, accessToken, 'attendance.csv').catch((e: Error) =>
      toast.error('Export failed', e.message),
    );

  if (!session) return <Skeleton className="h-96" />;
  const nextAction: Action | null = session.status === 'CREATED' ? 'start' : session.status === 'ACTIVE' ? 'end' : session.status === 'FINAL_VERIFICATION' ? 'close' : null;

  return (
    <>
      <PageHeader
        back={{ to: `${base}/sessions`, label: 'All lectures' }}
        title={`${session.course_code} · ${session.course_name}`}
        description={<SessionStatusBadge status={session.status} />}
        actions={
          <>
            {live && user?.role === 'PROFESSOR' && (
              <LinkButton to={`/professor/sessions/${session.id}/live`} icon={HiOutlineSignal}>
                Live screen
              </LinkButton>
            )}
            {nextAction && (
              <Button
                variant={nextAction === 'close' ? 'danger' : 'secondary'}
                icon={nextAction === 'start' ? HiOutlinePlay : nextAction === 'end' ? HiOutlineFlag : HiOutlineStopCircle}
                onClick={() => confirm.open(nextAction)}
              >
                {ACTION_COPY[nextAction].label}
              </Button>
            )}
            <Button variant="secondary" icon={HiOutlineArrowDownTray} onClick={exportCsv} disabled={!roster?.records.length}>
              Export CSV
            </Button>
          </>
        }
      />

      <Card className="mb-6">
        <DescriptionList
          items={[
            { label: 'Room', value: session.room ?? '—' },
            { label: 'Started', value: formatDateTime(session.started_at) },
            { label: 'Final check opened', value: formatDateTime(session.ended_at) },
            { label: 'Closed', value: formatDateTime(session.closed_at) },
          ]}
        />
      </Card>

      {roster && <LiveCountBoard counts={roster.counts} className="mb-6" />}

      <Card padding="none">
        <div className="p-5 pb-0 sm:p-6 sm:pb-0">
          <CardHeader title="Roster" description={live ? 'Refreshes every 10 seconds.' : undefined} />
        </div>
        <RosterTable rows={roster?.records} loading={isLoading} />
      </Card>

      {confirm.payload && (
        <ConfirmDialog
          open={confirm.isOpen}
          onClose={confirm.close}
          onConfirm={runAction}
          loading={transitioning}
          title={ACTION_COPY[confirm.payload].title}
          description={ACTION_COPY[confirm.payload].body}
          confirmLabel={ACTION_COPY[confirm.payload].label}
          variant={confirm.payload === 'close' ? 'danger' : 'primary'}
        />
      )}
    </>
  );
}
