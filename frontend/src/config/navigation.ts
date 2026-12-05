import { term } from '@/config/institution';
import type { IconName } from '@/utils/utilityFunction';
import type { Role } from '@/types';

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: IconName;
  /** Key into the badge-count map (pending work). */
  badgeKey?: 'pendingProfessors' | 'pendingDeviceRequests';
  /** Sidebar group heading, shown above the first item of each group. */
  section?: string;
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
    { id: 'approvals', label: 'Approvals', href: '/admin/approvals', icon: 'UserCheck', badgeKey: 'pendingProfessors', section: 'Accounts' },
    { id: 'users', label: 'Users', href: '/admin/users', icon: 'Users', section: 'Accounts' },
    { id: 'people', label: 'People', href: '/admin/people', icon: 'IdCard', section: 'Accounts' },
    { id: 'semesters', get label() { return term('semesters'); }, href: '/admin/semesters', icon: 'CalendarRange', section: 'Academics' },
    { id: 'departments', get label() { return term('departments'); }, href: '/admin/departments', icon: 'Building2', section: 'Academics' },
    { id: 'courses', label: 'Course Catalog', href: '/admin/courses', icon: 'BookOpen', section: 'Academics' },
    { id: 'offerings', label: 'Offerings', href: '/admin/offerings', icon: 'GraduationCap', section: 'Academics' },
    { id: 'imports', label: 'Imports', href: '/admin/imports', icon: 'Upload', section: 'Academics' },
    { id: 'sessions', label: 'Lectures', href: '/admin/sessions', icon: 'ClipboardList', section: 'Attendance' },
    { id: 'devices', label: 'Device Requests', href: '/admin/device-requests', icon: 'Smartphone', badgeKey: 'pendingDeviceRequests', section: 'Attendance' },
    { id: 'audit', label: 'Audit Log', href: '/admin/audit', icon: 'FileSearch', section: 'Attendance' },
  ],
};

/** The menu item for a path: longest matching href wins (/admin/users/x → Users, not Overview). */
export function activeNavItem(items: NavItem[], pathname: string): NavItem | undefined {
  return items
    .filter((i) => pathname === i.href || pathname.startsWith(`${i.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0];
}

/** Home › Section page › Details, labelled like the menu. */
export function breadcrumbsFor(items: NavItem[], pathname: string): { label: string; href: string; current: boolean }[] {
  const home = items[0];
  const active = activeNavItem(items, pathname);
  if (!home || !active) return [];
  const crumbs = [{ label: home.label, href: home.href, current: active === home && pathname === home.href }];
  if (active !== home) crumbs.push({ label: active.label, href: active.href, current: pathname === active.href });
  if (pathname !== active.href) crumbs.push({ label: 'Details', href: pathname, current: true });
  return crumbs;
}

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
