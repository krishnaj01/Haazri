import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { sessionsApi } from '@/api';
import { LiveCountBoard, ManualAttendanceModal, ReasonModal, SessionStatusBadge } from '@/components/attendance';
import { DynamicQR } from '@/components/attendance/DynamicQR';
import { BrandLogo, Wordmark } from '@/components/BrandLogo';
import { ThemeToggle } from '@/components/ThemeToggle';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { RadialProgress } from '@/components/ui/RadialProgress';
import { Tooltip } from '@/components/ui/Tooltip';
import { appConfig } from '@/config/runtime';
import { invalidate, useApiQuery } from '@/hooks/useApiQuery';
import { useCountdown } from '@/hooks/useCountdown';
import { useSessionSocket } from '@/hooks/useSessionSocket';
import { useAuthStore, useLiveSessionStore, useToastStore } from '@/store';
import { formatDuration, formatTime, getIconComponent, toAppError } from '@/utils';

const SOCKET_BADGE = {
  idle: { variant: 'neutral', label: 'Connecting' },
  connecting: { variant: 'neutral', label: 'Connecting' },
  open: { variant: 'success', label: 'Connected' },
  reconnecting: { variant: 'warning', label: 'Reconnecting' },
  closed: { variant: 'neutral', label: 'Offline' },
} as const;

/** Full-screen projector view: rotating QR, live counts, phase controls. */
export default function LiveSessionPage() {
  const { sessionId = '' } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToastStore();
  const live = useLiveSessionStore();
  const detailPath = `${useAuthStore((s) => s.user?.role) === 'ADMIN' ? '/admin' : '/professor'}/sessions/${sessionId}`;
  const [fullscreen, setFullscreen] = useState(Boolean(document.fullscreenElement));
  const { data: fetched } = useApiQuery(`session:${sessionId}`, () => sessionsApi.get(sessionId), { tags: ['sessions'] });
  const session = live.session?.id === sessionId ? live.session : fetched;
  const isLive = session?.status === 'ACTIVE' || session?.status === 'FINAL_VERIFICATION';
  const [confirm, setConfirm] = useState<'end' | 'close' | null>(null);
  const [busy, setBusy] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const isProfessor = useAuthStore((s) => s.user?.role) === 'PROFESSOR';

  useEffect(() => {
    if (fetched) useLiveSessionStore.getState().open(fetched);
  }, [fetched]);
  useEffect(() => () => useLiveSessionStore.getState().leave(), []);
  useEffect(() => {
    const onChange = () => setFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onChange);
    return () => document.removeEventListener('fullscreenchange', onChange);
  }, []);
  useEffect(() => {
    if (session) document.title = `${session.course_code} · live`;
  }, [session]);
  useSessionSocket(sessionId, Boolean(session && session.status !== 'CLOSED'));

  const windowEnd = session?.final_verification_expires_at ? Date.parse(session.final_verification_expires_at) : null;
  const windowStart = session?.ended_at ? Date.parse(session.ended_at) : null;
  const finalWindow = useCountdown(windowEnd, {
    offsetMs: live.clockOffsetMs,
    totalMs: windowEnd && windowStart ? windowEnd - windowStart : undefined,
    tickMs: 1000,
  });

  // Check-in QR is timed: shown until check_in_closes_at, then hidden until reopened.
  const checkInEnd = session?.check_in_closes_at ? Date.parse(session.check_in_closes_at) : null;
  const checkIn = useCountdown(session?.status === 'ACTIVE' ? checkInEnd : null, {
    offsetMs: live.clockOffsetMs,
    totalMs: appConfig.check_in_window_seconds * 1000,
    tickMs: 1000,
  });
  const checkInOpen = session?.status === 'ACTIVE' && !checkIn.expired;

  const act = async (action: 'start' | 'end' | 'close' | 'reopen-check-in') => {
    setBusy(true);
    try {
      useLiveSessionStore.getState().open(await sessionsApi.transition(sessionId, action));
      invalidate('sessions', 'roster');
      setConfirm(null);
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
    } finally {
      setBusy(false);
    }
  };

  const socketBadge = SOCKET_BADGE[live.socket];
  return (
    <div className="flex min-h-screen flex-col bg-base-200">
      <header className="navbar gap-3 border-b border-base-300 bg-base-100 px-4 sm:px-6">
        <Button variant="ghost" square size="sm" aria-label="Back to lecture" icon={getIconComponent('ChevronLeft', 18)} onClick={() => navigate(detailPath)} />
        <span className="hidden shrink-0 md:inline-flex">
          <Wordmark size={40} />
        </span>
        <span className="shrink-0 md:hidden">
          <BrandLogo size={32} />
        </span>
        <span aria-hidden className="hidden h-9 w-px shrink-0 bg-base-300 md:block" />
        <div className="min-w-0 flex-1">
          <Typography variant="h5" className="truncate font-semibold">
            {session ? `${session.course_code} · ${session.course_name}` : 'Loading…'}
          </Typography>
        </div>
        {session && (
          <span className="hidden sm:inline-flex">
            {session.status === 'ACTIVE' && !checkInOpen ? (
              <Badge variant="neutral" className="gap-1">
                {getIconComponent('Lock', 12)}
                Live · check-in closed
              </Badge>
            ) : (
              <SessionStatusBadge status={session.status} />
            )}
          </span>
        )}
        <Tooltip tip={`Live updates: ${socketBadge.label.toLowerCase()}`}>
          <Badge variant={socketBadge.variant} className="gap-1" aria-label={`Live updates: ${socketBadge.label}`}>
            <span className={`status status-xs bg-current ${live.socket === 'open' ? 'animate-pulse' : ''}`} />
            <span className="hidden sm:inline">{socketBadge.label}</span>
          </Badge>
        </Tooltip>
        <Tooltip tip={fullscreen ? 'Exit full screen' : 'Full screen'}>
          <Button
            variant="ghost"
            square
            size="sm"
            aria-label={fullscreen ? 'Exit full screen' : 'Full screen'}
            icon={getIconComponent(fullscreen ? 'Minimize' : 'Maximize', 18)}
            onClick={() =>
              void (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(() => undefined)
            }
          />
        </Tooltip>
        <ThemeToggle />
      </header>

      <main className="flex flex-1 flex-col items-center justify-center gap-8 p-4 sm:p-8 lg:flex-row lg:gap-12">
        {session?.status === 'CLOSED' ? (
          <div className="flex flex-col items-center gap-3 text-center">
            {getIconComponent('CheckCircle', 48, 'text-success')}
            <Typography variant="h4" className="font-semibold">
              Lecture closed
            </Typography>
            <Typography variant="body2" className="text-base-content/60">
              Scans are no longer accepted.
            </Typography>
            <div className="flex flex-wrap justify-center gap-2">
              <LinkButton to={detailPath}>View attendance</LinkButton>
              {isProfessor && (
                <Button variant="neutral" outline icon={getIconComponent('UserPlus', 16)} onClick={() => setManualOpen(true)}>
                  Add attendance
                </Button>
              )}
            </div>
          </div>
        ) : session?.status === 'CREATED' ? (
          <div className="flex flex-col items-center gap-3 text-center">
            {getIconComponent('Play', 48, 'text-primary')}
            <Typography variant="h4" className="font-semibold">
              Ready when you are
            </Typography>
            <Button icon={getIconComponent('Play', 18)} loading={busy} onClick={() => void act('start')}>
              Start lecture
            </Button>
          </div>
        ) : (
          <>
            {session?.status === 'ACTIVE' && !checkInOpen ? (
              <CheckInClosed
                closedAt={session.check_in_closes_at}
                busy={busy}
                onReopen={() => void act('reopen-check-in')}
                onAdd={isProfessor ? () => setManualOpen(true) : undefined}
              />
            ) : (
              <DynamicQR qr={isLive ? live.qr : null} clockOffsetMs={live.clockOffsetMs} />
            )}
            <div className="flex w-full max-w-sm flex-col gap-5">
              <LiveCountBoard counts={live.counts} vertical />
              {checkInOpen && (
                <div className="flex items-center gap-3 rounded-box border border-base-300 bg-base-100 p-4 shadow-sm">
                  <RadialProgress value={checkIn.progress * 100} size="sm" variant="primary" thickness="4px" showValue={false} />
                  <div className="min-w-0">
                    <Typography variant="body2">
                      Check-in closes in <span className="tabular font-semibold">{formatDuration(checkIn.seconds)}</span>
                    </Typography>
                    <Typography variant="caption" className="text-base-content/60">
                      Then the QR is hidden; you can reopen it.
                    </Typography>
                  </div>
                </div>
              )}
              {session?.status === 'FINAL_VERIFICATION' && (
                <Alert variant="warning" icon={<RadialProgress value={finalWindow.progress * 100} size="sm" variant="warning" thickness="4px" showValue={false} />}>
                  Final check closes in <span className="tabular font-semibold">{formatDuration(finalWindow.seconds)}</span>
                </Alert>
              )}
              {session?.status === 'ACTIVE' ? (
                <Button size="lg" variant="warning" icon={getIconComponent('Power', 18)} onClick={() => setConfirm('end')}>
                  End lecture · open final check
                </Button>
              ) : (
                <Button size="lg" variant="error" icon={getIconComponent('Power', 18)} onClick={() => setConfirm('close')}>
                  Close now
                </Button>
              )}
              {isProfessor && (
                <Button variant="neutral" outline icon={getIconComponent('UserPlus', 18)} onClick={() => setManualOpen(true)}>
                  Add attendance by roll no.
                </Button>
              )}
            </div>
          </>
        )}
      </main>

      <ManualAttendanceModal isOpen={manualOpen} onClose={() => setManualOpen(false)} sessionId={sessionId} courseCode={session?.course_code} />
      <ReasonModal
        isOpen={Boolean(confirm)}
        onClose={() => setConfirm(null)}
        loading={busy}
        title={confirm === 'close' ? 'Close the lecture now?' : 'End the lecture?'}
        message={
          confirm === 'close'
            ? 'Students who have not scanned the final QR will be marked incomplete.'
            : 'A new final-verification QR replaces the check-in QR. Students must scan it to be marked present.'
        }
        confirmText={confirm === 'close' ? 'Close lecture' : 'Open final check'}
        variant={confirm === 'close' ? 'error' : 'primary'}
        onConfirm={() => act(confirm ?? 'end')}
      />
    </div>
  );
}

/** Stands in for the QR once check-in has closed: no code on screen, nothing to photograph. */
const CheckInClosed: React.FC<{ closedAt: string | null; busy: boolean; onReopen: () => void; onAdd?: () => void }> = ({
  closedAt,
  busy,
  onReopen,
  onAdd,
}) => (
  <div className="flex flex-col items-center gap-6">
    <div className="flex size-[min(70vw,60vh,28rem)] flex-col items-center justify-center gap-4 rounded-3xl border-2 border-dashed border-base-300 bg-base-100 p-6 text-center shadow-sm sm:p-8">
      <span className="relative">
        <BrandLogo size={96} className="text-base-content/20" />
        <span className="absolute -right-3 -bottom-3 flex size-10 items-center justify-center rounded-full bg-base-200 text-base-content/70 ring-4 ring-base-100">
          {getIconComponent('Lock', 18)}
        </span>
      </span>
      <div>
        <Typography variant="h4" className="font-semibold">
          Check-in closed
        </Typography>
        <Typography variant="body2" className="mt-1 text-base-content/60">
          {closedAt ? `The check-in QR stopped at ${formatTime(closedAt)}.` : 'The check-in QR is off.'} Late arrivals can be added by roll number.
        </Typography>
      </div>
      <div className="flex flex-wrap justify-center gap-2">
        <Button icon={getIconComponent('RotateCcw', 18)} loading={busy} onClick={onReopen}>
          Reopen check-in · {Math.round(appConfig.check_in_window_seconds / 60)} min
        </Button>
        {onAdd && (
          <Button variant="neutral" outline icon={getIconComponent('UserPlus', 18)} onClick={onAdd}>
            Add attendance
          </Button>
        )}
      </div>
    </div>
    <Badge variant="neutral" className="gap-1">
      {getIconComponent('EyeOff', 14)}
      No QR on screen
    </Badge>
  </div>
);
