import React from 'react';

import { Badge } from '@/components/ui/Badge';
import { term } from '@/config/institution';
import type { AttendanceStatus, CredentialStatus, DeviceRequestStatus, Role, SessionStatus, UserStatus } from '@/types';
import { getIconComponent, type IconName } from '@/utils';

type Variant = 'neutral' | 'primary' | 'secondary' | 'accent' | 'info' | 'success' | 'warning' | 'error';
interface Spec {
  label: string;
  variant: Variant;
  icon?: IconName;
  live?: boolean;
}

/** One table per status family keeps labels and colours consistent everywhere. */
const SPECS = {
  role: {
    STUDENT: { get label() { return term('student'); }, variant: 'info' },
    PROFESSOR: { get label() { return term('professor'); }, variant: 'primary' },
    ADMIN: { label: 'Admin', variant: 'warning' },
  },
  user: {
    ONBOARDING: { label: 'Onboarding', variant: 'neutral' },
    ACTIVE: { label: 'Active', variant: 'success' },
    PENDING_APPROVAL: { label: 'Pending approval', variant: 'warning', icon: 'Clock' },
    REJECTED: { label: 'Rejected', variant: 'error', icon: 'X' },
    SUSPENDED: { label: 'Suspended', variant: 'error', icon: 'Ban' },
  },
  session: {
    CREATED: { label: 'Not started', variant: 'neutral' },
    ACTIVE: { label: 'Live · check-in', variant: 'success', live: true },
    FINAL_VERIFICATION: { label: 'Live · final check', variant: 'warning', live: true },
    CLOSED: { label: 'Closed', variant: 'neutral' },
  },
  attendance: {
    TEMPORARY: { label: 'Checked in', variant: 'warning', icon: 'Radio' },
    CONFIRMED: { label: 'Present', variant: 'success', icon: 'BadgeCheck' },
    EXPIRED: { label: 'Incomplete', variant: 'error', icon: 'X' },
  },
  credential: {
    ACTIVE: { label: 'Active', variant: 'success', icon: 'CheckCircle' },
    REVOKED: { label: 'Revoked', variant: 'neutral', icon: 'Ban' },
  },
  request: {
    PENDING: { label: 'Pending', variant: 'warning', icon: 'Clock' },
    APPROVED: { label: 'Approved', variant: 'success', icon: 'CheckCircle' },
    REJECTED: { label: 'Rejected', variant: 'error', icon: 'X' },
  },
} as const satisfies Record<string, Record<string, Spec>>;

const SpecBadge: React.FC<{ spec: Spec; className?: string }> = ({ spec, className = '' }) => (
  <Badge variant={spec.variant} size="sm" outline={!spec.live} className={`gap-1 whitespace-nowrap ${className}`}>
    {spec.live && <span className="status status-xs animate-pulse bg-current" />}
    {spec.icon && getIconComponent(spec.icon, 12)}
    {spec.label}
  </Badge>
);

type C = { className?: string };
export const RoleBadge = ({ role, className }: { role: Role } & C) => <SpecBadge spec={SPECS.role[role]} className={className} />;
export const UserStatusBadge = ({ status, className }: { status: UserStatus } & C) => <SpecBadge spec={SPECS.user[status]} className={className} />;
export const SessionStatusBadge = ({ status, className }: { status: SessionStatus } & C) => <SpecBadge spec={SPECS.session[status]} className={className} />;
export const AttendanceStatusBadge = ({ status, className }: { status: AttendanceStatus } & C) => (
  <SpecBadge spec={SPECS.attendance[status]} className={className} />
);
export const CredentialStatusBadge = ({ status, className }: { status: CredentialStatus } & C) => (
  <SpecBadge spec={SPECS.credential[status]} className={className} />
);
export const DeviceRequestStatusBadge = ({ status, className }: { status: DeviceRequestStatus } & C) => (
  <SpecBadge spec={SPECS.request[status]} className={className} />
);
