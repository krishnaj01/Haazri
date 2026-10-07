export const ROLES = ['STUDENT', 'PROFESSOR', 'ADMIN'] as const;
export type Role = (typeof ROLES)[number];

export const USER_STATUSES = ['ONBOARDING', 'ACTIVE', 'PENDING_APPROVAL', 'REJECTED', 'SUSPENDED'] as const;
export type UserStatus = (typeof USER_STATUSES)[number];

export const SESSION_STATUSES = ['CREATED', 'ACTIVE', 'FINAL_VERIFICATION', 'CLOSED'] as const;
export type SessionStatus = (typeof SESSION_STATUSES)[number];

export const ATTENDANCE_STATUSES = ['TEMPORARY', 'CONFIRMED', 'EXPIRED'] as const;
export type AttendanceStatus = (typeof ATTENDANCE_STATUSES)[number];

export type QRPhase = 'START' | 'FINAL';
export type CredentialStatus = 'ACTIVE' | 'REVOKED';
export type DeviceRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED';
export type ScanOutcome = 'challenge' | 'marked' | 'confirmed' | 'already_marked' | 'already_confirmed';
