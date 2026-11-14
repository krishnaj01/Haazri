import { createElement, type ReactElement } from 'react';
import type { IconType } from 'react-icons';
import {
  LuAlignCenter, LuArrowRight, LuAward, LuBadgeCheck, LuBookOpen, LuBuilding2, LuCalendar, LuCalendarRange,
  LuCheck, LuChevronDown, LuChevronLeft, LuChevronRight, LuChevronUp, LuChevronsUpDown, LuCircleAlert,
  LuCircleCheck, LuClipboardList, LuClock, LuCode, LuComponent, LuDatabase, LuDownload, LuExternalLink, LuEye,
  LuEyeOff, LuFileSearch, LuFingerprint, LuGraduationCap, LuHistory, LuInfinity, LuInfo, LuKeyRound, LuLaptop,
  LuLayers, LuLayoutDashboard, LuLock, LuLogOut, LuMaximize, LuPalette, LuPencil, LuPlay, LuPlus, LuPower, LuPresentation,
  LuQrCode, LuRadio, LuRainbow, LuRefreshCw, LuRotateCcw, LuSave, LuScanLine, LuScroll, LuSearch, LuSettings,
  LuShield, LuShieldCheck, LuShuffle, LuSmartphone, LuSquarePen, LuStar, LuTabletSmartphone, LuTrash2,
  LuTriangleAlert, LuType, LuUser, LuUserCheck, LuUserPlus, LuUsers, LuX, LuBan, LuBrush,
  LuUpload, LuFileText, LuIdCard, LuSun, LuMoon, LuMenu, LuCalendarCheck, LuMinimize, LuChartColumn, LuTable, LuTrendingUp,
} from 'react-icons/lu';

export const cn = (...classes: (string | undefined | null | false)[]): string => classes.filter(Boolean).join(' ');

export const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Name → icon registry (react-icons' Lucide set). Template components refer to icons by
 * name; an explicit registry keeps the bundle tree-shaken instead of importing every icon.
 */
export const ICONS = {
  AlertCircle: LuCircleAlert, AlertTriangle: LuTriangleAlert, AlignCenter: LuAlignCenter, ArrowRight: LuArrowRight,
  Award: LuAward, BadgeCheck: LuBadgeCheck, Ban: LuBan, BookOpen: LuBookOpen, Brush: LuBrush, Building2: LuBuilding2,
  Calendar: LuCalendar, CalendarRange: LuCalendarRange, Check: LuCheck, CheckCircle: LuCircleCheck,
  ChevronDown: LuChevronDown, ChevronLeft: LuChevronLeft, ChevronRight: LuChevronRight, ChevronUp: LuChevronUp,
  ChevronsUpDown: LuChevronsUpDown, ClipboardList: LuClipboardList, Clock: LuClock, Code: LuCode,
  Component: LuComponent, Database: LuDatabase, Download: LuDownload, Edit: LuSquarePen, ExternalLink: LuExternalLink,
  Eye: LuEye, EyeOff: LuEyeOff, Lock: LuLock, FileSearch: LuFileSearch, Fingerprint: LuFingerprint, GraduationCap: LuGraduationCap,
  History: LuHistory, Infinity: LuInfinity, Info: LuInfo, KeyRound: LuKeyRound, Laptop: LuLaptop, Layers: LuLayers,
  Layout: LuLayoutDashboard, LayoutDashboard: LuLayoutDashboard, LogOut: LuLogOut, Maximize: LuMaximize,
  Palette: LuPalette, Pencil: LuPencil, Play: LuPlay, Plus: LuPlus, Power: LuPower, Presentation: LuPresentation,
  QrCode: LuQrCode, Radio: LuRadio, Rainbow: LuRainbow, RefreshCw: LuRefreshCw, RotateCcw: LuRotateCcw, Save: LuSave,
  ScanLine: LuScanLine, Scroll: LuScroll, Search: LuSearch, Settings: LuSettings, Shield: LuShield,
  ShieldCheck: LuShieldCheck, Shuffle: LuShuffle, Smartphone: LuSmartphone, Star: LuStar,
  TabletSmartphone: LuTabletSmartphone, Trash: LuTrash2, Type: LuType, User: LuUser, UserCheck: LuUserCheck,
  UserPlus: LuUserPlus, Users: LuUsers, X: LuX,
  Sun: LuSun, Moon: LuMoon, Menu: LuMenu, CalendarCheck: LuCalendarCheck, Minimize: LuMinimize, BarChart: LuChartColumn, Table: LuTable, TrendingUp: LuTrendingUp,
  Upload: LuUpload, FileText: LuFileText, IdCard: LuIdCard,
} satisfies Record<string, IconType>;

export type IconName = keyof typeof ICONS;

export const getIconComponent = (iconName: string, size: number = 20, className?: string): ReactElement | null => {
  const Icon = (ICONS as Record<string, IconType>)[iconName];
  return Icon ? createElement(Icon, { size, className }) : null;
};

export const getAllIcons = (): Array<[string, IconType]> => Object.entries(ICONS);
