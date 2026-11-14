import { useEffect, useRef } from 'react';

import { sessionsApi } from '@/api';
import { POLL, wsUrl } from '@/config/env';
import { useLiveSessionStore } from '@/store';
import type { SessionSocketMessage } from '@/types';

const MAX_BACKOFF_MS = 15_000;

/**
 * Feeds the projector screen: ticket → WebSocket (QR each bucket, counts, status).
 * Reconnects with backoff; while disconnected, polls the QR so the code never goes stale.
 */
export function useSessionSocket(sessionId: string | undefined, enabled: boolean): void {
  const attempt = useRef(0);

  useEffect(() => {
    if (!sessionId || !enabled) return;
    const { receive, setSocket, setQR } = useLiveSessionStore.getState();
    const hideQR = () => receive({ type: 'qr_hidden', reason: 'check_in_closed' });
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pollTimer: number | undefined;
    let pingTimer: number | undefined;
    let disposed = false;

    const startPolling = () => {
      if (pollTimer) return;
      const poll = () =>
        sessionsApi
          .qr(sessionId)
          .then(setQR)
          .catch((e: unknown) => (e as { code?: string })?.code === 'check_in_closed' && hideQR());
      void poll();
      pollTimer = window.setInterval(poll, POLL.qrFallbackMs);
    };
    const stopPolling = () => {
      window.clearInterval(pollTimer);
      pollTimer = undefined;
    };
    const scheduleRetry = () => {
      startPolling();
      setSocket('reconnecting');
      retryTimer = window.setTimeout(() => void connect(), Math.min(MAX_BACKOFF_MS, 1000 * 2 ** attempt.current++));
    };
    const connect = async () => {
      setSocket(attempt.current ? 'reconnecting' : 'connecting');
      const ticket = await sessionsApi.wsTicket(sessionId).catch(() => null);
      if (disposed) return;
      if (!ticket) return scheduleRetry();
      socket = new WebSocket(wsUrl(`/ws/sessions/${sessionId}?ticket=${encodeURIComponent(ticket.ticket)}`));
      socket.onopen = () => {
        attempt.current = 0;
        stopPolling();
        setSocket('open');
        pingTimer = window.setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send('ping'), 25_000);
      };
      socket.onmessage = (event) => {
        try {
          receive(JSON.parse(event.data as string) as SessionSocketMessage);
        } catch {
          /* ignore malformed frames */
        }
      };
      socket.onclose = () => {
        window.clearInterval(pingTimer);
        if (!disposed) scheduleRetry();
      };
    };

    void connect();
    return () => {
      disposed = true;
      window.clearTimeout(retryTimer);
      window.clearInterval(pingTimer);
      stopPolling();
      socket?.close();
      setSocket('closed');
    };
  }, [sessionId, enabled]);
}
