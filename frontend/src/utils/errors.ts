import type { FetchBaseQueryError } from '@reduxjs/toolkit/query';
import type { SerializedError } from '@reduxjs/toolkit';

import type { ApiErrorBody } from '@/types/api';

/** Friendly copy for the stable backend error codes. Unknown codes fall back to the server message. */
const MESSAGES: Record<string, string> = {
  // auth
  domain_not_allowed: 'Please sign in with your @iitbhilai.ac.in Google account.',
  invalid_state: 'Your sign-in link expired. Please try again.',
  oauth_cancelled: 'Sign-in was cancelled.',
  access_denied: 'Sign-in was cancelled.',
  oidc_exchange_failed: 'Google sign-in failed. Please try again.',
  pending_approval: 'Your professor account is waiting for admin approval.',
  account_suspended: 'Your account is suspended. Contact the administrator.',
  account_rejected: 'Your account request was rejected.',
  refresh_reused: 'For your security you were signed out. Please sign in again.',
  // devices / webauthn
  registration_not_allowed: 'You already have a registered device. Request a device change instead.',
  no_active_device: 'Register this phone as your attendance device first.',
  credential_revoked: 'This device has been revoked. Request a device change.',
  credential_mismatch: 'This phone is not your registered attendance device.',
  clone_suspected: 'Security check failed for this passkey. Contact your professor.',
  webauthn_invalid: 'Verification failed. Please try again on your registered device.',
  credential_exists: 'This passkey is already registered.',
  request_pending: 'You already have a pending device change request.',
  // scanning
  qr_malformed: "That isn't an attendance QR code.",
  qr_invalid_signature: "That QR code isn't valid.",
  qr_expired_at_scan: 'That QR code had already expired. Scan the one on screen now.',
  scan_outside_session_window: 'This lecture is not accepting this scan right now.',
  scan_too_old: 'That scan is too old. Please scan again.',
  scan_time_in_future: "Your phone's clock looks wrong. Fix the time and scan again.",
  session_finalized: 'Attendance for this lecture is already finalised.',
  challenge_expired: 'Verification timed out. Please scan again.',
  no_temporary_record: "You didn't check in at the start of this lecture.",
  attendance_expired: 'Your attendance for this lecture has expired.',
  // sessions / courses
  session_already_open: 'This course already has an open lecture.',
  invalid_transition: 'That action is not possible in the lecture’s current state.',
  course_code_taken: 'A course with this code already exists.',
  invalid_professor: 'Choose an active, approved professor.',
  course_has_sessions: 'This course has lecture history — deactivate it instead.',
  // generic
  rate_limited: 'Too many attempts. Please wait a moment.',
  upstream_unavailable: 'A service is temporarily unavailable. Please retry.',
  cache_unavailable: 'The system is busy. Please retry in a moment.',
  network_error: "Can't reach the server. Check your connection.",
  webauthn_cancelled: 'Verification was cancelled.',
  webauthn_unsupported: 'This browser does not support passkeys.',
};

export interface AppErrorInfo {
  code: string;
  message: string;
  status?: number;
}

function isApiErrorBody(data: unknown): data is ApiErrorBody {
  return typeof data === 'object' && data !== null && 'error' in data;
}

export function messageFor(code: string, fallback?: string): string {
  return MESSAGES[code] ?? fallback ?? 'Something went wrong. Please try again.';
}

/** Normalise RTK Query / fetch / thrown errors into {code, message}. */
export function toAppError(error: unknown): AppErrorInfo {
  if (error && typeof error === 'object' && 'status' in error) {
    const e = error as FetchBaseQueryError;
    if (e.status === 'FETCH_ERROR' || e.status === 'TIMEOUT_ERROR') {
      return { code: 'network_error', message: messageFor('network_error') };
    }
    if (typeof e.status === 'number' && isApiErrorBody(e.data)) {
      const { code, message } = e.data.error;
      return { code, message: messageFor(code, message), status: e.status };
    }
  }
  if (error && typeof error === 'object' && 'code' in error && typeof (error as AppErrorInfo).code === 'string') {
    const e = error as AppErrorInfo;
    return { code: e.code, message: e.message || messageFor(e.code) };
  }
  const serialized = error as SerializedError | undefined;
  return { code: 'unknown', message: serialized?.message ?? messageFor('unknown') };
}
