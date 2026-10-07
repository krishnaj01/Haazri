import { useEffect, useRef } from 'react';

import { useAppDispatch } from '@/app/hooks';
import { POLL } from '@/config/constants';
import { wsUrl } from '@/config/env';
import { qrFetched, socketMessageReceived, socketStateChanged } from '@/features/sessions/sessionSlice';
import { useLazyCurrentQRQuery, useWsTicketMutation } from '@/services/api/endpoints/sessions';
import type { SessionSocketMessage } from '@/types/api';

const MAX_BACKOFF_MS = 15_000;

/**
 * Keeps the professor's live screen fed: ticket → WebSocket (QR every bucket, counts,
 * status). Reconnects with exponential backoff; while disconnected, polls the QR over
 * HTTP so the projector never shows a stale code.
 */
export function useSessionSocket(sessionId: string | undefined, enabled: boolean): void {
  const dispatch = useAppDispatch();
  const [getTicket] = useWsTicketMutation();
  const [fetchQR] = useLazyCurrentQRQuery();
  const attempt = useRef(0);

  useEffect(() => {
    if (!sessionId || !enabled) return;
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pollTimer: number | undefined;
    let pingTimer: number | undefined;
    let disposed = false;

    const startPolling = () => {
      if (pollTimer) return;
      const poll = async () => {
        const result = await fetchQR(sessionId);
        if (result.data) dispatch(qrFetched(result.data));
      };
      void poll();
      pollTimer = window.setInterval(poll, POLL.qrFallbackMs);
    };
    const stopPolling = () => {
      window.clearInterval(pollTimer);
      pollTimer = undefined;
    };

    const connect = async () => {
      dispatch(socketStateChanged(attempt.current ? 'reconnecting' : 'connecting'));
      const ticket = await getTicket(sessionId).unwrap().catch(() => null);
      if (disposed) return;
      if (!ticket) return scheduleRetry();

      socket = new WebSocket(wsUrl(`/ws/sessions/${sessionId}?ticket=${encodeURIComponent(ticket.ticket)}`));
      socket.onopen = () => {
        attempt.current = 0;
        stopPolling();
        dispatch(socketStateChanged('open'));
        pingTimer = window.setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send('ping'), 25_000);
      };
      socket.onmessage = (event) => {
        try {
          dispatch(socketMessageReceived(JSON.parse(event.data as string) as SessionSocketMessage));
        } catch {
          /* ignore malformed frames */
        }
      };
      socket.onclose = () => {
        window.clearInterval(pingTimer);
        if (!disposed) scheduleRetry();
      };
    };

    const scheduleRetry = () => {
      startPolling();
      dispatch(socketStateChanged('reconnecting'));
      const delay = Math.min(MAX_BACKOFF_MS, 1000 * 2 ** attempt.current++);
      retryTimer = window.setTimeout(() => void connect(), delay);
    };

    void connect();
    return () => {
      disposed = true;
      window.clearTimeout(retryTimer);
      window.clearInterval(pingTimer);
      stopPolling();
      socket?.close();
      dispatch(socketStateChanged('closed'));
    };
  }, [sessionId, enabled, dispatch, getTicket, fetchQR]);
}
