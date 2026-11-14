import { create } from 'zustand';

import type { AttendanceCounts, LectureSession, QRCode, SessionSocketMessage } from '@/types';

export type SocketState = 'idle' | 'connecting' | 'open' | 'reconnecting' | 'closed';

interface LiveSessionState {
  session: LectureSession | null;
  qr: QRCode | null;
  /** server_time − Date.now(): keeps countdowns right on phones with skewed clocks. */
  clockOffsetMs: number;
  counts: AttendanceCounts;
  socket: SocketState;
  open: (session: LectureSession) => void;
  setSocket: (state: SocketState) => void;
  receive: (message: SessionSocketMessage) => void;
  setQR: (qr: QRCode) => void;
  leave: () => void;
}

const EMPTY_COUNTS: AttendanceCounts = { temporary: 0, confirmed: 0, expired: 0 };
const INITIAL = { session: null, qr: null, clockOffsetMs: 0, counts: EMPTY_COUNTS, socket: 'idle' as SocketState };

/** The professor's projector screen: QR, live counts and socket health. */
export const useLiveSessionStore = create<LiveSessionState>()((set, get) => ({
  ...INITIAL,
  open: (session) => set(get().session?.id === session.id ? { session } : { ...INITIAL, session }),
  setSocket: (socket) => set({ socket }),
  setQR: (qr) => set({ qr, clockOffsetMs: qr.server_time - Date.now() }),
  receive: (message) => {
    switch (message.type) {
      case 'qr': {
        const { type: _type, ...qr } = message;
        set({ qr, clockOffsetMs: qr.server_time - Date.now() });
        break;
      }
      case 'counts':
        set({ counts: { temporary: message.temporary, confirmed: message.confirmed, expired: message.expired } });
        break;
      case 'status':
        set(message.session.status === 'CLOSED' ? { session: message.session, qr: null } : { session: message.session });
        break;
      case 'qr_hidden': // check-in closed: the server stops sending codes
        set({ qr: null });
        break;
      default:
        break;
    }
  },
  leave: () => set(INITIAL),
}));
