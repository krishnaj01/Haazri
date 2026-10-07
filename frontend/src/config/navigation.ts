import type { IconType } from 'react-icons';
import {
  HiOutlineAcademicCap,
  HiOutlineClipboardDocumentList,
  HiOutlineClock,
  HiOutlineDevicePhoneMobile,
  HiOutlineDocumentMagnifyingGlass,
  HiOutlineHome,
  HiOutlinePresentationChartLine,
  HiOutlineQrCode,
  HiOutlineUserGroup,
  HiOutlineUserPlus,
} from 'react-icons/hi2';

import type { Role } from '@/types/domain';

export interface NavItem {
  to: string;
  label: string;
  icon: IconType;
  /** Exact match for index routes so they don't stay highlighted on child pages. */
  end?: boolean;
  /** Key into a badge-count map (e.g. pending approvals). */
  badgeKey?: 'pendingProfessors' | 'pendingDeviceRequests';
}

export const NAVIGATION: Record<Role, NavItem[]> = {
  STUDENT: [
    { to: '/student', label: 'Dashboard', icon: HiOutlineHome, end: true },
    { to: '/scan', label: 'Scan QR', icon: HiOutlineQrCode },
    { to: '/student/history', label: 'My attendance', icon: HiOutlineClock },
    { to: '/student/device', label: 'My device', icon: HiOutlineDevicePhoneMobile },
  ],
  PROFESSOR: [
    { to: '/professor', label: 'Dashboard', icon: HiOutlineHome, end: true },
    { to: '/professor/courses', label: 'My courses', icon: HiOutlineAcademicCap },
    { to: '/professor/sessions', label: 'Lectures', icon: HiOutlinePresentationChartLine },
    { to: '/professor/device-requests', label: 'Device requests', icon: HiOutlineDevicePhoneMobile, badgeKey: 'pendingDeviceRequests' },
  ],
  ADMIN: [
    { to: '/admin', label: 'Overview', icon: HiOutlineHome, end: true },
    { to: '/admin/approvals', label: 'Approvals', icon: HiOutlineUserPlus, badgeKey: 'pendingProfessors' },
    { to: '/admin/users', label: 'Users', icon: HiOutlineUserGroup },
    { to: '/admin/courses', label: 'Courses', icon: HiOutlineAcademicCap },
    { to: '/admin/sessions', label: 'Lectures', icon: HiOutlineClipboardDocumentList },
    { to: '/admin/device-requests', label: 'Device requests', icon: HiOutlineDevicePhoneMobile, badgeKey: 'pendingDeviceRequests' },
    { to: '/admin/audit', label: 'Audit log', icon: HiOutlineDocumentMagnifyingGlass },
  ],
};
