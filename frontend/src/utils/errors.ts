import { domainsText, termLc } from '@/config/institution';

/** Friendly copy for the backend's stable error codes; unknown codes fall back to the server message. */
/** Messages that name the institution's domain or its words for people (read at call time). */
const dynamicMessages = (): Record<string, string> => ({
  domain_not_allowed: `Please sign in with your ${domainsText()} Google account.`,
  pending_approval: `Your ${termLc('professor')} account is waiting for admin approval.`,
  invalid_professor: `Choose an active, approved ${termLc('professor')}.`,
  clone_suspected: `Security check failed for this passkey. Contact your ${termLc('professor')}.`,
});

const MESSAGES: Record<string, string> = {
  invalid_state: 'Your sign-in link expired. Please try again.',
  oauth_cancelled: 'Sign-in was cancelled.',
  access_denied: 'Sign-in was cancelled.',
  oidc_exchange_failed: 'Google sign-in failed. Please try again.',
  account_suspended: 'Your account is suspended. Contact the administrator.',
  account_rejected: 'Your account request was rejected.',
  refresh_reused: 'For your security you were signed out. Please sign in again.',
  registration_not_allowed: 'You already have a registered device. Request a device change instead.',
  no_active_device: 'Register this phone as your attendance device first.',
  credential_revoked: 'This device has been revoked. Request a device change.',
  credential_mismatch: 'This phone is not your registered attendance device.',
  webauthn_invalid: 'Verification failed. Please try again on your registered device.',
  credential_exists: 'This passkey is already registered.',
  request_pending: 'You already have a pending device change request.',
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
  session_already_open: 'This course already has an open lecture.',
  invalid_transition: 'That action is not possible in the lecture’s current state.',
  course_code_taken: 'A course with this code already exists.',
  course_has_sessions: 'This course has lecture history — deactivate it instead.',
  rate_limited: 'Too many attempts. Please wait a moment.',
  upstream_unavailable: 'A service is temporarily unavailable. Please retry.',
  cache_unavailable: 'The system is busy. Please retry in a moment.',
  network_error: "Can't reach the server. Check your connection.",
  webauthn_cancelled: 'Verification was cancelled.',
  webauthn_unsupported: 'This browser does not support passkeys.',
  not_enrolled: 'You are not enrolled in this course. Ask your professor or the admin to enroll you.',
  offering_not_found: 'Course offering not found.',
  offering_inactive: 'This course offering is inactive.',
  offering_exists: 'This course is already offered in that semester.',
  offering_has_lectures: 'Lectures were held for this offering — deactivate it instead.',
  course_has_offerings: 'This course has been offered — deactivate it instead.',
  semester_in_use: 'This semester has course offerings and cannot be deleted.',
  department_in_use: 'This department is used by courses or people.',
  import_invalid: 'The file could not be read. Check that it matches the template.',
  import_conflict: 'Related records changed while importing. Nothing was imported — please upload again.',
};

export interface AppErrorInfo {
  code: string;
  message: string;
  status?: number;
  details?: unknown;
}

export function messageFor(code: string, fallback?: string): string {
  return dynamicMessages()[code] ?? MESSAGES[code] ?? fallback ?? 'Something went wrong. Please try again.';
}

/** Normalise anything thrown (ApiError, WebAuthnError, Error) into {code, message}. */
export function toAppError(error: unknown): AppErrorInfo {
  if (error && typeof error === 'object' && 'code' in error && typeof (error as AppErrorInfo).code === 'string') {
    const e = error as AppErrorInfo;
    return { code: e.code, message: e.message || messageFor(e.code), status: e.status, details: e.details };
  }
  return { code: 'unknown', message: error instanceof Error ? error.message : messageFor('unknown') };
}
