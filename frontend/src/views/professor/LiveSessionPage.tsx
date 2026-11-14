import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { sessionsApi } from '@/api';
import { LiveCountBoard, ReasonModal, SessionStatusBadge } from '@/components/attendance';
import { DynamicQR } from '@/components/attendance/DynamicQR';
import { ThemeToggle } from '@/components/ThemeToggle';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button, LinkButton } from '@/components/ui/Button';
import { RadialProgress } from '@/components/ui/RadialProgress';
import { Tooltip } from '@/components/ui/Tooltip';
import { invalidate, useApiQuery } from '@/hooks/useApiQuery';
import { useCountdown } from '@/hooks/useCountdown';
import { useSessionSocket } from '@/hooks/useSessionSocket';
import { useAuthStore, useLiveSessionStore, useToastStore } from '@/store';
import { formatDuration, getIconComponent, toAppError } from '@/utils';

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

  const act = async (action: 'start' | 'end' | 'close') => {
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
        <div className="min-w-0 flex-1">
          <Typography variant="h5" className="truncate font-semibold">
            {session ? `${session.course_code} · ${session.course_name}` : 'Loading…'}
          </Typography>
        </div>
        {session && (
          <span className="hidden sm:inline-flex">
            <SessionStatusBadge status={session.status} />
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
            <LinkButton to={detailPath}>View attendance</LinkButton>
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
            <DynamicQR qr={isLive ? live.qr : null} clockOffsetMs={live.clockOffsetMs} />
            <div className="flex w-full max-w-sm flex-col gap-5">
              <LiveCountBoard counts={live.counts} vertical />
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
            </div>
          </>
        )}
      </main>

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
