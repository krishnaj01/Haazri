import type { ProgramDef, PublicInstitution } from '@/types';

/**
 * Fallback institution values, used only if GET /api/v1/config fails. No imports from the
 * runtime config here, so runtime.ts can use them without an import cycle.
 */
export type TermKey =
  | 'professor'
  | 'professors'
  | 'student'
  | 'students'
  | 'roll_no'
  | 'roll_nos'
  | 'semester'
  | 'semesters'
  | 'department'
  | 'departments';

export const DEFAULT_TERMS: Record<TermKey, string> = {
  professor: 'Professor',
  professors: 'Professors',
  student: 'Student',
  students: 'Students',
  roll_no: 'Roll number',
  roll_nos: 'Roll numbers',
  semester: 'Semester',
  semesters: 'Semesters',
  department: 'Department',
  departments: 'Departments',
};

export const DEFAULT_PROGRAMS: ProgramDef[] = [
  { code: 'BTECH', label: 'B.Tech' },
  { code: 'MTECH', label: 'M.Tech' },
  { code: 'MSC', label: 'M.Sc' },
  { code: 'PHD', label: 'PhD' },
];

export const DEFAULT_INSTITUTION: PublicInstitution = {
  name: 'Your Institute',
  short_name: 'Institute',
  email_domains: [],
  programs: DEFAULT_PROGRAMS,
  terms: DEFAULT_TERMS,
  roll_no_pattern: null,
};
