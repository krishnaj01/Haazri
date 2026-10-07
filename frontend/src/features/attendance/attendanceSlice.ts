import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

import type { AttendanceRecord } from '@/types/api';
import type { QRPhase, ScanOutcome } from '@/types/domain';

/** The student's scan → verify flow as a small state machine. */
export type ScanStep = 'idle' | 'scanning' | 'validating' | 'verifying' | 'done' | 'error';

interface AttendanceFlowState {
  step: ScanStep;
  phase: QRPhase | null;
  sessionId: string | null;
  outcome: ScanOutcome | null;
  record: AttendanceRecord | null;
  error: { code: string; message: string } | null;
}

const initialState: AttendanceFlowState = {
  step: 'idle',
  phase: null,
  sessionId: null,
  outcome: null,
  record: null,
  error: null,
};

const attendanceSlice = createSlice({
  name: 'attendanceFlow',
  initialState,
  reducers: {
    scanStarted() {
      return { ...initialState, step: 'scanning' as const };
    },
    qrCaptured(state) {
      state.step = 'validating';
      state.error = null;
    },
    challengeReceived(state, { payload }: PayloadAction<{ sessionId: string; phase: QRPhase }>) {
      state.step = 'verifying';
      state.sessionId = payload.sessionId;
      state.phase = payload.phase;
    },
    scanFinished(
      state,
      { payload }: PayloadAction<{ outcome: ScanOutcome; record: AttendanceRecord | null; phase: QRPhase }>,
    ) {
      state.step = 'done';
      state.outcome = payload.outcome;
      state.record = payload.record;
      state.phase = payload.phase;
    },
    scanFailed(state, { payload }: PayloadAction<{ code: string; message: string }>) {
      state.step = 'error';
      state.error = payload;
    },
    scanReset() {
      return initialState;
    },
  },
  selectors: { selectScanFlow: (state) => state },
});

export const { scanStarted, qrCaptured, challengeReceived, scanFinished, scanFailed, scanReset } =
  attendanceSlice.actions;
export const { selectScanFlow } = attendanceSlice.selectors;
export default attendanceSlice;
