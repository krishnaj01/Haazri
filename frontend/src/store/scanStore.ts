import { create } from 'zustand';

import { attendanceApi } from '@/api';
import { getAssertion, WebAuthnError } from '@/services/webauthn';
import type { AttendanceRecord, QRPhase, ScanOutcome } from '@/types';
import { messageFor, toAppError } from '@/utils/errors';

/** The student's scan → verify flow as a small state machine. */
export type ScanStep = 'idle' | 'scanning' | 'validating' | 'verifying' | 'done' | 'error';

interface ScanState {
  step: ScanStep;
  phase: QRPhase | null;
  outcome: ScanOutcome | null;
  record: AttendanceRecord | null;
  error: { code: string; message: string } | null;
  start: () => void;
  reset: () => void;
  /** `scannedAt` = the instant the QR was decoded (client clock); judged server-side. */
  submit: (rawToken: string, scannedAt: number) => Promise<void>;
}

const INITIAL = { step: 'idle' as ScanStep, phase: null, outcome: null, record: null, error: null };

/** Accept our deep link (`…/scan?t=…`) or a bare token. */
export function tokenFromScan(raw: string): string {
  try {
    return new URL(raw).searchParams.get('t') ?? raw;
  } catch {
    return raw.trim();
  }
}

export const useScanStore = create<ScanState>()((set) => ({
  ...INITIAL,
  start: () => set({ ...INITIAL, step: 'scanning' }),
  reset: () => set(INITIAL),
  submit: async (rawToken, scannedAt) => {
    set({ step: 'validating', error: null });
    try {
      const opts = await attendanceApi.scanOptions(tokenFromScan(rawToken), scannedAt);
      if (opts.outcome !== 'challenge' || !opts.options) {
        set({ step: 'done', outcome: opts.outcome, record: opts.record, phase: opts.phase });
        return;
      }
      set({ step: 'verifying', phase: opts.phase });
      const assertion = await getAssertion(opts.options);
      const result = await attendanceApi.scanVerify({
        session_id: opts.session_id,
        phase: opts.phase,
        assertion,
        device_info: { ua: navigator.userAgent.slice(0, 200), platform: navigator.platform || 'unknown' },
      });
      set({ step: 'done', outcome: result.outcome, record: result.record });
    } catch (error) {
      const info =
        error instanceof WebAuthnError
          ? { code: error.code, message: messageFor(error.code, error.message) }
          : toAppError(error);
      set({ step: 'error', error: { code: info.code, message: info.message } });
    }
  },
}));
