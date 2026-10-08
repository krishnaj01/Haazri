/** DTOs mirroring the backend pydantic schemas. Dates are ISO strings; *_ms fields are epoch ms. */
import type {
  AttendanceStatus,
  CredentialStatus,
  DeviceRequestStatus,
  QRPhase,
  Role,
  ScanOutcome,
  SessionStatus,
  UserStatus,
} from '@/types/domain';

export type ID = string;

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown; request_id?: string | null };
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface PageQuery {
  page?: number;
  size?: number;
}

// ---- auth / users ----
export interface UserPublic {
  id: ID;
  email: string;
  name: string;
  avatar_url: string | null;
  role: Role | null;
  status: UserStatus;
}

export interface UserDetail extends UserPublic {
  devices_used: number;
  status_reason: string | null;
  approved_at: string | null;
  last_login_at: string | null;
  created_at: string;
}

export interface Me extends UserDetail {
  permissions: string[];
  has_active_device: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: Me;
}

export interface AdminStats {
  users_by_role: Record<string, number>;
  pending_professors: number;
  pending_device_requests: number;
  suspended_users: number;
}

export interface AuditEvent {
  id: ID;
  ts: string;
  service: string;
  event_type: string;
  actor_id: ID | null;
  actor_role: string | null;
  entity_type: string | null;
  entity_id: string | null;
  session_id: ID | null;
  ip: string | null;
  request_id: string | null;
  metadata: Record<string, unknown>;
}

// ---- devices ----
export interface Credential {
  id: ID;
  device_label: string | null;
  status: CredentialStatus;
  device_type: string | null;
  backed_up: boolean;
  registered_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  revoked_by: ID | null;
  revocation_reason: string | null;
}

export interface RegistrationWindow {
  id: ID;
  opened_at: string;
  expires_at: string;
  reason: string | null;
}

export interface DeviceRequest {
  id: ID;
  student_id: ID;
  reviewer_id: ID | null;
  reason: string;
  status: DeviceRequestStatus;
  created_at: string;
  reviewed_by: ID | null;
  reviewed_at: string | null;
  review_note: string | null;
}

/** A professor or admin a student can address a device-change request to. */
export interface Reviewer {
  id: ID;
  name: string;
  email: string;
  role: Role;
}

export interface MyDeviceRequest extends DeviceRequest {
  reviewer: Reviewer | null;
}

export interface DeviceRequestWithStudent extends DeviceRequest {
  student: UserPublic;
  devices_used: number;
}

export interface MyDevices {
  devices_used: number;
  active: Credential | null;
  history: Credential[];
  pending_request: MyDeviceRequest | null;
  open_window: RegistrationWindow | null;
  can_register: boolean;
}

export interface DeviceHistory {
  student: UserPublic;
  devices_used: number;
  active: Credential | null;
  history: Credential[];
}

// ---- courses / sessions ----
export interface Course {
  id: ID;
  code: string;
  name: string;
  semester: string;
  professor_id: ID;
  is_active: boolean;
  created_at: string;
  professor: { id: ID; name: string; email: string } | null;
}

export interface CourseInput {
  code: string;
  name: string;
  semester: string;
  professor_id: ID;
}

export interface LectureSession {
  id: ID;
  course_id: ID;
  course_code: string;
  course_name: string;
  professor_id: ID;
  status: SessionStatus;
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
  final_verification_expires_at: string | null;
  closed_at: string | null;
}

export interface QRCode {
  token: string;
  url: string;
  phase: QRPhase;
  issued_at: number;
  expires_at: number;
  rotation_seconds: number;
  server_time: number;
}

export interface AttendanceCounts {
  temporary: number;
  confirmed: number;
  expired: number;
}

export type SessionSocketMessage =
  | ({ type: 'qr' } & QRCode)
  | ({ type: 'counts' } & AttendanceCounts)
  | { type: 'status'; session: LectureSession }
  | { type: 'pong'; server_time: number };

// ---- attendance ----
export interface AttendanceRecord {
  id: ID;
  student_id: ID;
  lecture_session_id: ID;
  course_id: ID;
  status: AttendanceStatus;
  start_scanned_at: string;
  started_at: string;
  final_scanned_at: string | null;
  confirmed_at: string | null;
  expired_at: string | null;
}

export interface SessionBrief {
  id: ID;
  course_id: ID;
  course_code: string;
  course_name: string;
  status: SessionStatus;
  started_at: string | null;
  ended_at: string | null;
  closed_at: string | null;
}

export interface MyAttendance extends AttendanceRecord {
  session: SessionBrief | null;
}

export interface CourseSummary {
  course_id: ID;
  course_code: string;
  course_name: string;
  semester: string;
  lectures_held: number;
  confirmed: number;
  expired: number;
  temporary: number;
  percentage: number;
}

export interface SessionRosterRow extends AttendanceRecord {
  student: { id: ID; name: string; email: string } | null;
}

export interface SessionRoster {
  session: SessionBrief;
  counts: AttendanceCounts;
  records: SessionRosterRow[];
}

export interface ScanOptionsResponse {
  outcome: ScanOutcome;
  session_id: ID;
  phase: QRPhase;
  options: PublicKeyCredentialRequestOptionsJSON | null;
  record: AttendanceRecord | null;
  expires_in: number | null;
}

export interface ScanVerifyResponse {
  outcome: ScanOutcome;
  record: AttendanceRecord;
}

// WebAuthn JSON shapes (as exchanged with @simplewebauthn/browser).
export type PublicKeyCredentialRequestOptionsJSON = Record<string, unknown> & { challenge: string };
export type PublicKeyCredentialCreationOptionsJSON = Record<string, unknown> & { challenge: string };
