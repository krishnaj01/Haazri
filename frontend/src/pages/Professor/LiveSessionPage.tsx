import { useEffect } from 'react';
import { HiArrowLeft, HiOutlineArrowsPointingOut, HiOutlineFlag, HiOutlinePlay, HiOutlineStopCircle } from 'react-icons/hi2';
import { useNavigate, useParams } from 'react-router';

import { CountdownRing } from '@/components/domain/CountdownRing';
import { DynamicQR } from '@/components/domain/DynamicQR';
import { LiveCountBoard } from '@/components/domain/LiveCountBoard';
import { SessionStatusBadge } from '@/components/domain/StatusBadges';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Badge, Button, Callout, ConfirmDialog, EmptyState, IconButton, LinkButton, Text, useToast } from '@/components/ui';
import { useAppDispatch, useAppSelector } from '@/app/hooks';
import { liveSessionLeft, liveSessionOpened, selectLiveSession } from '@/features/sessions/sessionSlice';
import { useSessionSocket } from '@/features/sessions/useSessionSocket';
import { useCountdown } from '@/hooks/useCountdown';
import { useDisclosure } from '@/hooks/useDisclosure';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSessionQuery, useTransitionSessionMutation } from '@/services/api/endpoints/sessions';
import { toAppError } from '@/utils/errors';
import { formatDuration } from '@/utils/format';

const SOCKET_BADGE = {
  idle: { tone: 'neutral', label: 'Connecting' },
  connecting: { tone: 'neutral', label: 'Connecting' },
  open: { tone: 'success', label: 'Live' },
  reconnecting: { tone: 'warning', label: 'Reconnecting' },
  closed: { tone: 'neutral', label: 'Offline' },
} as const;

/** Full-screen projector view: rotating QR, live counts, phase controls. */
export default function LiveSessionPage() {
  const { sessionId = '' } = useParams();
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const toast = useToast();
  const { data: fetched } = useSessionQuery(sessionId);
  const live = useAppSelector(selectLiveSession);
  const session = live.activeSession?.id === sessionId ? live.activeSession : fetched;
  const isLive = session?.status === 'ACTIVE' || session?.status === 'FINAL_VERIFICATION';
  const [transition, { isLoading }] = useTransitionSessionMutation();
  const confirm = useDisclosure<'end' | 'close'>();
  useDocumentTitle(session ? `${session.course_code} · live` : 'Live lecture');

  useEffect(() => {
    if (fetched) dispatch(liveSessionOpened(fetched));
  }, [fetched, dispatch]);
  useEffect(() => () => void dispatch(liveSessionLeft()), [dispatch]);
  useSessionSocket(sessionId, Boolean(session && session.status !== 'CLOSED'));

  const windowEnd = session?.final_verification_expires_at ? Date.parse(session.final_verification_expires_at) : null;
  const windowStart = session?.ended_at ? Date.parse(session.ended_at) : null;
  const finalWindow = useCountdown(windowEnd, {
    offsetMs: live.clockOffsetMs,
    totalMs: windowEnd && windowStart ? windowEnd - windowStart : undefined,
    tickMs: 1000,
  });

  const act = async (action: 'start' | 'end' | 'close') => {
    try {
      const updated = await transition({ id: sessionId, action }).unwrap();
      dispatch(liveSessionOpened(updated));
      confirm.close();
    } catch (e) {
      toast.error('Action failed', toAppError(e).message);
    }
  };

  const socketBadge = SOCKET_BADGE[live.socket];

  return (
    <div className="flex min-h-dvh flex-col bg-bg">
      <header className="flex flex-wrap items-center gap-3 border-b border-border px-4 py-3 sm:px-6">
        <IconButton icon={HiArrowLeft} label="Back to lecture" onClick={() => navigate(`/professor/sessions/${sessionId}`)} />
        <div className="min-w-0">
          <Text size="lg" weight="semibold" className="truncate">
            {session ? `${session.course_code} · ${session.course_name}` : 'Loading…'}
          </Text>
          {session?.room && (
            <Text tone="muted" size="xs">
              {session.room}
            </Text>
          )}
        </div>
        {session && <SessionStatusBadge status={session.status} />}
        <div className="ml-auto flex items-center gap-2">
          <Badge tone={socketBadge.tone} dot={live.socket === 'open' ? 'pulse' : true}>
            {socketBadge.label}
          </Badge>
          <IconButton
            icon={HiOutlineArrowsPointingOut}
            label="Full screen"
            onClick={() => void document.documentElement.requestFullscreen?.().catch(() => undefined)}
          />
          <ThemeToggle />
        </div>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center gap-8 p-4 sm:p-8 lg:flex-row lg:items-center lg:gap-12">
        {session?.status === 'CLOSED' ? (
          <EmptyState
            icon={HiOutlineStopCircle}
            title="Lecture closed"
            description="Scans are no longer accepted."
            action={<LinkButton to={`/professor/sessions/${sessionId}`}>View attendance</LinkButton>}
          />
        ) : session?.status === 'CREATED' ? (
          <EmptyState
            icon={HiOutlinePlay}
            title="Ready when you are"
            description="Start the lecture to show the check-in QR."
            action={<Button icon={HiOutlinePlay} loading={isLoading} onClick={() => void act('start')}>Start lecture</Button>}
          />
        ) : (
          <>
            <DynamicQR qr={isLive ? live.currentQR : null} clockOffsetMs={live.clockOffsetMs} />
            <div className="flex w-full max-w-sm flex-col gap-5">
              <LiveCountBoard counts={live.counts} className="sm:grid-cols-1" />
              {session?.status === 'FINAL_VERIFICATION' && (
                <Callout tone="warning" title="Final verification window" action={<CountdownRing size="md" tone="warning" progress={finalWindow.progress} label={formatDuration(finalWindow.seconds)} />}>
                  Closes automatically when the timer ends.
                </Callout>
              )}
              {session?.status === 'ACTIVE' ? (
                <Button size="lg" variant="secondary" icon={HiOutlineFlag} onClick={() => confirm.open('end')}>
                  End lecture · open final check
                </Button>
              ) : (
                <Button size="lg" variant="danger" icon={HiOutlineStopCircle} onClick={() => confirm.open('close')}>
                  Close now
                </Button>
              )}
            </div>
          </>
        )}
      </main>

      <ConfirmDialog
        open={confirm.isOpen}
        onClose={confirm.close}
        onConfirm={() => act(confirm.payload ?? 'end')}
        loading={isLoading}
        title={confirm.payload === 'close' ? 'Close the lecture now?' : 'End the lecture?'}
        description={
          confirm.payload === 'close'
            ? 'Students who have not scanned the final QR will be marked incomplete.'
            : 'A new final-verification QR replaces the check-in QR. Students must scan it to be marked present.'
        }
        confirmLabel={confirm.payload === 'close' ? 'Close lecture' : 'Open final check'}
        variant={confirm.payload === 'close' ? 'danger' : 'primary'}
      />
    </div>
  );
}
