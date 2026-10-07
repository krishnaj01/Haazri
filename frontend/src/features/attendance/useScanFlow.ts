import { useCallback } from 'react';

import { useAppDispatch, useAppSelector } from '@/app/hooks';
import {
  challengeReceived,
  qrCaptured,
  scanFailed,
  scanFinished,
  scanReset,
  scanStarted,
  selectScanFlow,
} from '@/features/attendance/attendanceSlice';
import { useScanOptionsMutation, useScanVerifyMutation } from '@/services/api/endpoints/attendance';
import { getAssertion, WebAuthnError } from '@/services/webauthn';
import { messageFor, toAppError } from '@/utils/errors';

/** Extract the token whether the camera read our URL (`…/scan?t=…`) or a bare token. */
export function tokenFromScan(raw: string): string {
  try {
    const url = new URL(raw);
    return url.searchParams.get('t') ?? raw;
  } catch {
    return raw.trim();
  }
}

function deviceInfo(): Record<string, string> {
  return { ua: navigator.userAgent.slice(0, 200), platform: navigator.platform || 'unknown' };
}

/**
 * scan → /scan/options (QR judged at scannedAt) → passkey (biometric/PIN) → /scan/verify.
 * `scannedAt` must be captured the instant the QR was decoded (client clock).
 */
export function useScanFlow() {
  const dispatch = useAppDispatch();
  const flow = useAppSelector(selectScanFlow);
  const [options] = useScanOptionsMutation();
  const [verify] = useScanVerifyMutation();

  const submit = useCallback(
    async (rawToken: string, scannedAt: number) => {
      dispatch(qrCaptured());
      try {
        const opts = await options({ qr_token: tokenFromScan(rawToken), scanned_at: scannedAt }).unwrap();
        if (opts.outcome !== 'challenge' || !opts.options) {
          dispatch(scanFinished({ outcome: opts.outcome, record: opts.record, phase: opts.phase }));
          return;
        }
        dispatch(challengeReceived({ sessionId: opts.session_id, phase: opts.phase }));
        const assertion = await getAssertion(opts.options);
        const result = await verify({
          session_id: opts.session_id,
          phase: opts.phase,
          assertion,
          device_info: deviceInfo(),
        }).unwrap();
        dispatch(scanFinished({ outcome: result.outcome, record: result.record, phase: opts.phase }));
      } catch (error) {
        if (error instanceof WebAuthnError) {
          dispatch(scanFailed({ code: error.code, message: messageFor(error.code, error.message) }));
        } else {
          const { code, message } = toAppError(error);
          dispatch(scanFailed({ code, message }));
        }
      }
    },
    [dispatch, options, verify],
  );

  return {
    flow,
    submit,
    start: useCallback(() => dispatch(scanStarted()), [dispatch]),
    reset: useCallback(() => dispatch(scanReset()), [dispatch]),
  };
}
