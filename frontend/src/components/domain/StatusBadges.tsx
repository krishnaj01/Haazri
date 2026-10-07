import type { IconType } from 'react-icons';
import {
  HiOutlineCheckBadge,
  HiOutlineCheckCircle,
  HiOutlineClock,
  HiOutlineNoSymbol,
  HiOutlinePause,
  HiOutlineSignal,
  HiOutlineXCircle,
} from 'react-icons/hi2';

import { Badge, type Tone } from '@/components/ui';
import type {
  AttendanceStatus,
  CredentialStatus,
  DeviceRequestStatus,
  Role,
  SessionStatus,
  UserStatus,
} from '@/types/domain';

interface BadgeSpec {
  label: string;
  tone: Tone;
  icon?: IconType;
  dot?: boolean | 'pulse';
}

/** One table per status family keeps labels/colours consistent across every screen. */
const SPECS = {
  role: {
    STUDENT: { label: 'Student', tone: 'info' },
    PROFESSOR: { label: 'Professor', tone: 'primary' },
    ADMIN: { label: 'Admin', tone: 'warning' },
  },
  user: {
    ONBOARDING: { label: 'Onboarding', tone: 'neutral' },
    ACTIVE: { label: 'Active', tone: 'success', dot: true },
    PENDING_APPROVAL: { label: 'Pending approval', tone: 'warning', icon: HiOutlineClock },
    REJECTED: { label: 'Rejected', tone: 'danger', icon: HiOutlineXCircle },
    SUSPENDED: { label: 'Suspended', tone: 'danger', icon: HiOutlineNoSymbol },
  },
  session: {
    CREATED: { label: 'Not started', tone: 'neutral', icon: HiOutlinePause },
    ACTIVE: { label: 'Live · check-in', tone: 'success', dot: 'pulse' },
    FINAL_VERIFICATION: { label: 'Live · final check', tone: 'warning', dot: 'pulse' },
    CLOSED: { label: 'Closed', tone: 'neutral' },
  },
  attendance: {
    TEMPORARY: { label: 'Checked in', tone: 'warning', icon: HiOutlineSignal },
    CONFIRMED: { label: 'Present', tone: 'success', icon: HiOutlineCheckBadge },
    EXPIRED: { label: 'Incomplete', tone: 'danger', icon: HiOutlineXCircle },
  },
  credential: {
    ACTIVE: { label: 'Active', tone: 'success', icon: HiOutlineCheckCircle },
    REVOKED: { label: 'Revoked', tone: 'neutral', icon: HiOutlineNoSymbol },
  },
  request: {
    PENDING: { label: 'Pending', tone: 'warning', icon: HiOutlineClock },
    APPROVED: { label: 'Approved', tone: 'success', icon: HiOutlineCheckCircle },
    REJECTED: { label: 'Rejected', tone: 'danger', icon: HiOutlineXCircle },
  },
} as const satisfies Record<string, Record<string, BadgeSpec>>;

function SpecBadge({ spec, className }: { spec: BadgeSpec; className?: string }) {
  return (
    <Badge tone={spec.tone} icon={spec.icon} dot={spec.dot} className={className}>
      {spec.label}
    </Badge>
  );
}

type WithClass = { className?: string };

export const RoleBadge = ({ role, className }: { role: Role } & WithClass) => <SpecBadge spec={SPECS.role[role]} className={className} />;
export const UserStatusBadge = ({ status, className }: { status: UserStatus } & WithClass) => (
  <SpecBadge spec={SPECS.user[status]} className={className} />
);
export const SessionStatusBadge = ({ status, className }: { status: SessionStatus } & WithClass) => (
  <SpecBadge spec={SPECS.session[status]} className={className} />
);
export const AttendanceStatusBadge = ({ status, className }: { status: AttendanceStatus } & WithClass) => (
  <SpecBadge spec={SPECS.attendance[status]} className={className} />
);
export const CredentialStatusBadge = ({ status, className }: { status: CredentialStatus } & WithClass) => (
  <SpecBadge spec={SPECS.credential[status]} className={className} />
);
export const DeviceRequestStatusBadge = ({ status, className }: { status: DeviceRequestStatus } & WithClass) => (
  <SpecBadge spec={SPECS.request[status]} className={className} />
);
