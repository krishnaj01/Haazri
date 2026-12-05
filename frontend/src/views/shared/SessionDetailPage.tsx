import { useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { attendanceApi, sessionsApi, type SessionTransition } from '@/api';
import {
  LiveCountBoard,
  ManualAttendanceModal,
  PageHeader,
  ReasonModal,
  RosterTable,
  SessionStatusBadge,
  UserCell,
} from '@/components/attendance';
import { ChartCard } from '@/components/charts/ChartCard';
import { EChart } from '@/components/charts/EChart';
import { SegmentedBar } from '@/components/charts/Figures';
import { cumulativeLines } from '@/components/charts/options';
import { pct, useChartColors } from '@/components/charts/theme';
import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { term, termLc } from '@/config/institution';
import { appConfig } from '@/config/runtime';
import { invalidate, useApiQuery } from '@/hooks/useApiQuery';
import { useNow } from '@/hooks/useNow';
import { useAuthStore, useToastStore } from '@/store';
import { formatDateTime, formatTime, getIconComponent, toAppError, type IconName } from '@/utils';

const ACTION: Record<SessionTransition, { title: string; body: string; label: string; icon: IconName }> = {
  start: { title: 'Start this lecture?', get body() { return `${term('students')} can check in as soon as the QR is shown.`; }, label: 'Start', icon: 'Play' },
  end: { title: 'Open final verification?', get body() { return `${term('students')} who checked in must scan the final QR within the window.`; }, label: 'Open final check', icon: 'Power' },
  close: { title: 'Close this lecture?', get body() { return `No more scans will be accepted. Unconfirmed ${termLc('students')} will be marked incomplete.`; }, label: 'Close lecture', icon: 'Power' },
  'stop-check-in': {
    title: 'Stop check-in now?',
    body: 'The check-in QR is hidden and new check-ins are refused. You can reopen it while the lecture runs.',
    label: 'Stop check-in',
    icon: 'Lock',
  },
  'reopen-check-in': {
    title: 'Reopen check-in?',
    body: `The check-in QR is shown again for ${Math.round(appConfig.check_in_window_seconds / 60)} minutes.`,
    label: 'Reopen check-in',
    icon: 'RotateCcw',
  },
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
  const [manualOpen, setManualOpen] = useState(false);
  // Ticks while live, and refreshes as soon as check-in is stopped or reopened (its deadline changes).
  const now = useNow(5000, session?.status === 'ACTIVE', session?.check_in_closes_at);
  const navigate = useNavigate();
  const c = useChartColors();
  const { data: course } = useApiQuery(
    `stats:offering:${session?.offering_id ?? ''}`,
    () => attendanceApi.offeringStats(session?.offering_id ?? ''),
    { tags: ['sessions', 'attendance'], enabled: Boolean(session?.offering_id) && session?.status === 'CLOSED' },
  );
  const timeline = useMemo(() => {
    if (!session?.started_at || !roster) return null;
    const start = Date.parse(session.started_at);
    const minutes = (iso: string) => Math.max(0, (Date.parse(iso) - start) / 60000);
    const scanned = roster.records.filter((r) => r.start_scanned_at);
    return {
      // Manual records have no scan time, so they aren't arrivals.
      checkins: scanned.map((r) => minutes(r.start_scanned_at as string)),
      scanned,
      confirmed: roster.records.filter((r) => r.final_scanned_at).map((r) => minutes(r.final_scanned_at as string)),
      finalOpened: session.ended_at ? minutes(session.ended_at) : null,
      total: roster.records.length + roster.absent.length,
    };
  }, [session, roster]);
  const timelineOption = useMemo(
    () =>
      timeline
        ? cumulativeLines(
            c,
            [
              { name: 'Checked in', color: c.series, minutes: timeline.checkins },
              { name: 'Confirmed', color: c.series2, minutes: timeline.confirmed },
            ],
            timeline.total,
            'Minutes since the lecture started',
            timeline.finalOpened != null ? [{ minute: Math.round(timeline.finalOpened * 10) / 10, label: 'Final check opened' }] : [],
          )
        : null,
    [c, timeline],
  );

  if (!session) return <div className="skeleton m-6 h-96" />;
  const next: SessionTransition | null =
    session.status === 'CREATED' ? 'start' : session.status === 'ACTIVE' ? 'end' : session.status === 'FINAL_VERIFICATION' ? 'close' : null;
  const checkInClosed = session.status === 'ACTIVE' && session.check_in_closes_at != null && Date.parse(session.check_in_closes_at) <= now;
  const isProfessor = role === 'PROFESSOR';
  // Check-in ends at its timer or when the final check opens, whichever came first.
  const checkInEndMs = [session.check_in_closes_at, session.ended_at]
    .filter((d): d is string => Boolean(d))
    .map(Date.parse)
    .reduce<number | null>((a, b) => (a == null ? b : Math.min(a, b)), null);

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
              {session.open_to_all ? `Open to all ${termLc('students')}` : `Enrolled ${termLc('students')} only`}
            </Badge>
          </span>
        }
        actions={
          <>
            {live && isProfessor && (
              <LinkButton to={`/professor/sessions/${session.id}/live`} icon={getIconComponent('Radio', 16)}>
                Live screen
              </LinkButton>
            )}
            {isProfessor && (
              <Button variant="neutral" outline icon={getIconComponent('UserPlus', 16)} onClick={() => setManualOpen(true)}>
                Add attendance
              </Button>
            )}
            {isProfessor && session.status === 'ACTIVE' && !checkInClosed && (
              <Button variant="neutral" outline icon={getIconComponent('Lock', 16)} onClick={() => setConfirm('stop-check-in')}>
                Stop check-in
              </Button>
            )}
            {checkInClosed && (
              <Button variant="neutral" outline icon={getIconComponent('RotateCcw', 16)} onClick={() => setConfirm('reopen-check-in')}>
                Reopen check-in
              </Button>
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
        <CardBody className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['Started', formatDateTime(session.started_at)],
            [
              session.status === 'ACTIVE' && checkInEndMs != null && checkInEndMs > now ? 'Check-in closes' : 'Check-in closed',
              checkInEndMs != null ? formatTime(new Date(checkInEndMs).toISOString()) : '—',
            ],
            ['Final check opened', formatDateTime(session.ended_at)],
            ['Closed', formatDateTime(session.closed_at)],
          ].map(([label, value]) => (
            <div key={label}>
              <Typography variant="caption" className="text-base-content/70">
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
      {roster && timeline && timelineOption && (roster.records.length > 0 || roster.absent.length > 0) && (
        <div className="mb-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
          <ChartCard title="Outcome" subtitle={live ? 'So far — final scans still open' : 'Everyone expected at this lecture'}>
            <SegmentedBar
              label="Lecture outcome"
              parts={[
                { label: 'Present', value: roster.counts.confirmed, color: c.present },
                { label: live ? 'Awaiting final scan' : 'Left early', value: roster.counts.temporary + roster.counts.expired, color: c.incomplete },
                { label: 'Absent', value: roster.absent.length, color: c.absent },
              ]}
            />
            {course && course.enrolled > 0 && course.lectures.some((l) => l.session_id === session.id) && (
              <div className="grid grid-cols-2 gap-3 pt-2 text-sm">
                <div>
                  <div className="text-xs text-base-content/70">This lecture (enrolled)</div>
                  <div className="text-xl font-bold">{pct(course.lectures.find((l) => l.session_id === session.id)?.rate ?? 0)}</div>
                </div>
                <div>
                  <div className="text-xs text-base-content/70">Course average</div>
                  <div className="text-xl font-bold">{pct(course.rate)}</div>
                </div>
              </div>
            )}
          </ChartCard>
          <ChartCard
            className="lg:col-span-2"
            title="Arrivals"
            subtitle="How many had checked in and confirmed, minute by minute"
            legend={[
              { label: 'Checked in', color: c.series },
              { label: 'Confirmed', color: c.series2 },
            ]}
            empty={!timeline.checkins.length}
            emptyText={roster.records.length ? `No scans — everyone here was added by ${termLc('roll_no')}.` : 'No one has checked in yet.'}
            table={{
              columns: [term('student'), 'Checked in (min)', 'Confirmed (min)'],
              rows: timeline.scanned.map((r, i) => [r.student?.name ?? r.student_id, timeline.checkins[i].toFixed(1), r.final_scanned_at ? ((Date.parse(r.final_scanned_at) - Date.parse(session.started_at as string)) / 60000).toFixed(1) : '—']),
            }}
          >
            <EChart option={timelineOption} label="Cumulative check-ins and confirmations since the lecture started" />
          </ChartCard>
        </div>
      )}
      <RosterTable title="Roster" rows={roster?.records} loading={loading} onRowClick={(r) => navigate(`${base}/students/${r.student_id}`)} />
      {roster && roster.absent.length > 0 && (
        <Card bordered className="mt-6 shadow-sm">
          <CardBody>
            <Typography variant="body2" className="font-semibold">
              Enrolled but not checked in ({roster.absent.length})
            </Typography>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {roster.absent.map((p) => (
                <div
                  key={p.id}
                  role="link"
                  tabIndex={0}
                  className="cursor-pointer rounded-lg p-1 hover:bg-base-200"
                  onClick={() => navigate(`${base}/students/${p.id}`)}
                  onKeyDown={(e) => e.key === 'Enter' && navigate(`${base}/students/${p.id}`)}
                >
                  <UserCell name={p.name} email={p.email} avatarUrl={p.avatar_url} />
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      )}
      <ManualAttendanceModal isOpen={manualOpen} onClose={() => setManualOpen(false)} sessionId={session.id} courseCode={session.course_code} />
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
