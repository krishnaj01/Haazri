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

// ---- academic structure ----
/** A code from the institution's configured programs (GET /config → institution.programs). */
export type Program = string;

export interface Ref {
  id: ID;
  code: string;
  name: string;
}

export interface Department extends Ref {
  created_at: string;
}

export interface Semester extends Ref {
  start_date: string;
  end_date: string;
  is_current: boolean;
  created_at: string;
}

export interface Course extends Ref {
  credits: number | null;
  is_active: boolean;
  department: Ref | null;
  created_at: string;
  offerings_count: number;
}

export interface OfferingProfessor {
  id: ID;
  name: string;
  email: string;
  avatar_url: string | null;
  is_primary: boolean;
}

export interface Offering {
  id: ID;
  course: Ref & { credits: number | null; department: Ref | null };
  semester: Ref & { is_current: boolean };
  is_active: boolean;
  /** Required attendance % for this offering; null = the institute default. */
  attendance_threshold: number | null;
  professors: OfferingProfessor[];
  enrolled_count: number;
  created_at: string;
}

export interface StudentBrief {
  roll_no: string | null;
  program: Program | null;
  batch_year: number | null;
  department: Ref | null;
}

export interface Enrollment {
  student_id: ID;
  name: string;
  email: string;
  avatar_url: string | null;
  source: 'MANUAL' | 'API' | 'CSV';
  enrolled_at: string;
  profile: StudentBrief | null;
}

export interface AcademicProfile extends StudentBrief {
  user_id: ID;
  email: string;
  name: string;
  avatar_url: string | null;
  role: 'STUDENT' | 'PROFESSOR';
  designation: string | null;
  updated_at: string;
}

export interface MyAcademics {
  profile: AcademicProfile | null;
  offerings: Offering[];
}

export type ImportKind = 'departments' | 'semesters' | 'courses' | 'offerings' | 'professors' | 'students' | 'enrollments';

export interface ImportColumn {
  name: string;
  required: boolean;
  description: string;
  example: string;
}

export interface ImportKindInfo {
  kind: ImportKind;
  title: string;
  description: string;
  columns: ImportColumn[];
}

export interface ImportRowError {
  row: number; // 1-based data row; CSV line = row + 1; 0 = the whole file
  column: string | null;
  value: string | null;
  message: string;
}

export interface ImportReport {
  kind: ImportKind;
  dry_run: boolean;
  total_rows: number;
  created: number;
  skipped: number;
  failed: number;
  errors: ImportRowError[];
  skipped_rows: { row: number; reason: string }[];
}

// ---- sessions ----

export interface LectureSession {
  id: ID;
  offering_id: ID;
  course_code: string;
  course_name: string;
  semester_name: string;
  professor_id: ID;
  professor_ids: ID[];
  open_to_all: boolean;
  status: SessionStatus;
  created_at: string;
  started_at: string | null;
  /** The check-in QR is shown (and accepted) until then; reopening moves it forward. */
  check_in_closes_at: string | null;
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
  | { type: 'qr_hidden'; reason: 'check_in_closed' }
  | { type: 'pong'; server_time: number };

// ---- attendance ----
export interface AttendanceRecord {
  id: ID;
  student_id: ID;
  lecture_session_id: ID;
  offering_id: ID;
  status: AttendanceStatus;
  /** SCAN = QR + passkey; MANUAL = added by a professor by roll number. */
  source: AttendanceSource;
  /** Professor who added it by hand (MANUAL) or confirmed a check-in by hand. */
  marked_by: ID | null;
  /** Null for manual records (nobody scanned). */
  start_scanned_at: string | null;
  started_at: string;
  final_scanned_at: string | null;
  confirmed_at: string | null;
  expired_at: string | null;
}

export interface SessionBrief {
  id: ID;
  offering_id: ID;
  course_code: string;
  course_name: string;
  semester_name: string;
  open_to_all: boolean;
  status: SessionStatus;
  started_at: string | null;
  ended_at: string | null;
  closed_at: string | null;
}

export interface MyAttendance extends AttendanceRecord {
  session: SessionBrief | null;
}

export interface CourseSummary {
  offering_id: ID;
  course_code: string;
  course_name: string;
  semester: string;
  enrolled: boolean;
  lectures_held: number;
  confirmed: number;
  expired: number;
  temporary: number;
  percentage: number;
}

export interface SessionRosterRow extends AttendanceRecord {
  student: { id: ID; name: string; email: string; avatar_url?: string | null } | null;
}

export interface SessionRoster {
  session: SessionBrief;
  counts: AttendanceCounts;
  records: SessionRosterRow[];
  absent: { id: ID; name: string; email: string; avatar_url?: string | null }[];
}

export type AttendanceSource = 'SCAN' | 'MANUAL';

export type ManualOutcome = 'marked' | 'confirmed' | 'already_confirmed' | 'not_found' | 'not_enrolled';

export interface ManualMarkResult {
  roll_no: string;
  outcome: ManualOutcome;
  student: { id: ID; name: string; email: string; avatar_url?: string | null } | null;
}

export interface ManualMarkResponse {
  results: ManualMarkResult[];
  counts: AttendanceCounts;
}

export interface ProgramDef {
  code: string;
  label: string;
}

/** The deploying college (backend/config/haazri.yaml → `institution`). */
export interface PublicInstitution {
  name: string;
  short_name: string;
  email_domains: string[];
  programs: ProgramDef[];
  /** Every renamable UI word (defaults filled in by the server). */
  terms: Record<string, string>;
  roll_no_pattern: string | null;
}

/** GET /config: tunables from backend/config/haazri.yaml that the client shows. */
export interface PublicConfig {
  institution: PublicInstitution;
  attendance_threshold: number;
  at_risk_min_lectures: number;
  streak_alert: number;
  qr_rotation_seconds: number;
  check_in_window_seconds: number;
  final_window_seconds: number;
  min_final_window_seconds: number;
  max_final_window_seconds: number;
  report_timezone: string;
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

// ---- dashboard stats (attendance /me/stats, /stats/*; auth /admin/audit/summary) ----------------
export interface WeekPoint {
  week_start: string;
  held: number;
  present: number;
  incomplete: number;
}

export interface MyStats {
  weeks: WeekPoint[];
}

export interface CountBucket {
  label: string;
  count: number;
}

export interface Projection {
  can_miss: number | null;
  need_in_a_row: number | null;
}

export interface StudentStanding {
  student: { id: ID; name: string; email: string; avatar_url?: string | null };
  offering_id: ID;
  course_code: string;
  attended: number;
  incomplete: number; // checked in, never confirmed ("left early")
  held: number;
  percentage: number;
  current_streak: number;
  longest_streak: number;
  projection: Projection;
  /** Required % for this course: its own, or the global one. */
  threshold: number;
}

export interface SlotPoint {
  weekday: number; // 0 = Monday
  hour: number;
  lectures: number;
  rate: number;
}

export interface LecturePoint {
  session_id: ID;
  started_at: string;
  present: number;
  incomplete: number;
  absent: number;
  rate: number; // enrolled students present / enrolled
}

export interface OfferingStats {
  /** Required % for this course: its own, or the global one. */
  threshold: number;
  offering_id: ID;
  course_code: string;
  course_name: string;
  held: number;
  enrolled: number;
  rate: number;
  lectures: LecturePoint[];
  students: StudentStanding[];
  checkin_minutes: CountBucket[];
  slots: SlotPoint[];
}

export interface CourseRate {
  offering_id: ID;
  course_code: string;
  course_name: string;
  held: number;
  enrolled: number;
  rate: number;
}

export interface StatsOverview {
  days: number;
  lectures_held: number;
  present: number;
  incomplete: number;
  rate: number;
  courses: CourseRate[];
  daily: { date: string; lectures: number; present: number }[];
  weekly: { week_start: string; rate: number }[];
  at_risk: StudentStanding[];
  streaks: StudentStanding[];
  checkin_minutes: CountBucket[];
  slots: SlotPoint[];
}

export type LectureOutcomeKind = 'present' | 'incomplete' | 'absent';

export interface LectureOutcome {
  session_id: ID;
  started_at: string;
  outcome: LectureOutcomeKind;
  checkin_minutes: number | null;
  lecture_rate: number;
}

export interface CourseStanding {
  offering_id: ID;
  course_code: string;
  course_name: string;
  held: number;
  present: number;
  incomplete: number;
  absent: number;
  percentage: number;
  class_rate: number;
  current_streak: number;
  longest_streak: number;
  projection: Projection;
  /** Required % for this course: its own, or the global one. */
  threshold: number;
  lectures: LectureOutcome[];
}

export interface StudentReport {
  student: { id: ID; name: string; email: string; avatar_url?: string | null };
  percentage: number;
  held: number;
  present: number;
  courses: CourseStanding[];
}

export interface AuditSummary {
  days: number;
  by_event: { key: string; count: number }[];
  scan_rejections: { key: string; count: number }[];
  daily_rejections: { date: string; count: number }[];
}
