import type { IconName } from '@/utils/utilityFunction';
import type { Role } from '@/types';

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: IconName;
  /** Key into the badge-count map (pending work). */
  badgeKey?: 'pendingProfessors' | 'pendingDeviceRequests';
}

/** Sidebar menus per role (the template loaded these from an API; ours are static config). */
export const NAVIGATION: Record<Role, NavItem[]> = {
  STUDENT: [
    { id: 'dashboard', label: 'Dashboard', href: '/student', icon: 'LayoutDashboard' },
    { id: 'scan', label: 'Scan QR', href: '/scan', icon: 'QrCode' },
    { id: 'history', label: 'My Attendance', href: '/student/history', icon: 'History' },
    { id: 'device', label: 'My Device', href: '/student/device', icon: 'Smartphone' },
  ],
  PROFESSOR: [
    { id: 'dashboard', label: 'Dashboard', href: '/professor', icon: 'LayoutDashboard' },
    { id: 'courses', label: 'My Courses', href: '/professor/courses', icon: 'GraduationCap' },
    { id: 'sessions', label: 'Lectures', href: '/professor/sessions', icon: 'Presentation' },
    { id: 'devices', label: 'Device Requests', href: '/professor/device-requests', icon: 'Smartphone', badgeKey: 'pendingDeviceRequests' },
  ],
  ADMIN: [
    { id: 'overview', label: 'Overview', href: '/admin', icon: 'LayoutDashboard' },
    { id: 'approvals', label: 'Approvals', href: '/admin/approvals', icon: 'UserCheck', badgeKey: 'pendingProfessors' },
    { id: 'users', label: 'Users', href: '/admin/users', icon: 'Users' },
    { id: 'courses', label: 'Courses', href: '/admin/courses', icon: 'GraduationCap' },
    { id: 'sessions', label: 'Lectures', href: '/admin/sessions', icon: 'ClipboardList' },
    { id: 'devices', label: 'Device Requests', href: '/admin/device-requests', icon: 'Smartphone', badgeKey: 'pendingDeviceRequests' },
    { id: 'audit', label: 'Audit Log', href: '/admin/audit', icon: 'FileSearch' },
  ],
};

/** Where a signed-in user belongs, based on onboarding/approval status and role. */
export function homePathFor(user: { status: string; role: Role | null; has_active_device?: boolean } | null): string {
  if (!user) return '/login';
  switch (user.status) {
    case 'ONBOARDING':
      return '/onboarding';
    case 'PENDING_APPROVAL':
      return '/pending-approval';
    case 'REJECTED':
    case 'SUSPENDED':
      return '/account-status';
    default:
      break;
  }
  if (user.role === 'ADMIN') return '/admin';
  if (user.role === 'PROFESSOR') return '/professor';
  return user.has_active_device ? '/student' : '/student/device';
}
