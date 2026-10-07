import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { AttendanceCounts, LectureSession, QRCode, SessionSocketMessage } from '@/types/api';

export type SocketState = 'idle' | 'connecting' | 'open' | 'reconnecting' | 'closed';

interface LiveSessionState {
  activeSession: LectureSession | null;
  currentQR: QRCode | null;
  /** server_time - Date.now() at receipt, to show accurate countdowns on skewed clocks. */
  clockOffsetMs: number;
  counts: AttendanceCounts;
  socket: SocketState;
}

const emptyCounts: AttendanceCounts = { temporary: 0, confirmed: 0, expired: 0 };
const initialState: LiveSessionState = {
  activeSession: null,
  currentQR: null,
  clockOffsetMs: 0,
  counts: emptyCounts,
  socket: 'idle',
};

const sessionSlice = createSlice({
  name: 'liveSession',
  initialState,
  reducers: {
    liveSessionOpened(state, { payload }: PayloadAction<LectureSession>) {
      if (state.activeSession?.id !== payload.id) return { ...initialState, activeSession: payload };
      state.activeSession = payload;
    },
    socketStateChanged(state, { payload }: PayloadAction<SocketState>) {
      state.socket = payload;
    },
    socketMessageReceived(state, { payload }: PayloadAction<SessionSocketMessage>) {
      switch (payload.type) {
        case 'qr': {
          const { type: _type, ...qr } = payload;
          state.currentQR = qr;
          state.clockOffsetMs = qr.server_time - Date.now();
          break;
        }
        case 'counts':
          state.counts = { temporary: payload.temporary, confirmed: payload.confirmed, expired: payload.expired };
          break;
        case 'status':
          state.activeSession = payload.session;
          if (payload.session.status === 'CLOSED') state.currentQR = null;
          break;
        default:
          break;
      }
    },
    qrFetched(state, { payload }: PayloadAction<QRCode>) {
      state.currentQR = payload;
      state.clockOffsetMs = payload.server_time - Date.now();
    },
    liveSessionLeft() {
      return initialState;
    },
  },
  selectors: { selectLiveSession: (state) => state },
});

export const { liveSessionOpened, socketStateChanged, socketMessageReceived, qrFetched, liveSessionLeft } =
  sessionSlice.actions;
export const { selectLiveSession } = sessionSlice.selectors;
export default sessionSlice;
