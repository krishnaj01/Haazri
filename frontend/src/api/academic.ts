import { apiClient } from '@/core';
import type {
  AcademicProfile,
  Course,
  Department,
  Enrollment,
  ImportKind,
  ImportKindInfo,
  ImportReport,
  MyAcademics,
  Offering,
  Page,
  Program,
  Semester,
} from '@/types';

const A = '/academic';

interface PageQuery {
  page?: number;
  size?: number;
  q?: string;
}

export interface OfferingQuery extends PageQuery {
  semester_id?: string;
  course_id?: string;
  department_id?: string;
  professor_id?: string;
  active?: boolean;
  current?: boolean;
}

export interface ProfileQuery extends PageQuery {
  role?: 'STUDENT' | 'PROFESSOR';
  department_id?: string;
  program?: Program;
  batch_year?: number;
}

export const academicApi = {
  me: () => apiClient.get<MyAcademics>(`${A}/me`),

  departments: (params: PageQuery = {}) => apiClient.get<Page<Department>>(`${A}/departments`, { params }),
  createDepartment: (body: { code: string; name: string }) => apiClient.post<Department>(`${A}/departments`, body),
  updateDepartment: (id: string, body: { name: string }) => apiClient.patch<Department>(`${A}/departments/${id}`, body),
  deleteDepartment: (id: string) => apiClient.delete<void>(`${A}/departments/${id}`),

  semesters: (params: PageQuery = {}) => apiClient.get<Page<Semester>>(`${A}/semesters`, { params }),
  createSemester: (body: { code: string; name: string; start_date: string; end_date: string; is_current: boolean }) =>
    apiClient.post<Semester>(`${A}/semesters`, body),
  updateSemester: (id: string, body: { name?: string; start_date?: string; end_date?: string }) =>
    apiClient.patch<Semester>(`${A}/semesters/${id}`, body),
  makeCurrentSemester: (id: string) => apiClient.post<Semester>(`${A}/semesters/${id}/make-current`),
  deleteSemester: (id: string) => apiClient.delete<void>(`${A}/semesters/${id}`),

  courses: (params: PageQuery & { department_id?: string; active?: boolean } = {}) =>
    apiClient.get<Page<Course>>(`${A}/courses`, { params }),
  createCourse: (body: { code: string; name: string; department_id?: string | null; credits?: number | null }) =>
    apiClient.post<Course>(`${A}/courses`, body),
  updateCourse: (id: string, body: { name?: string; department_id?: string | null; credits?: number | null; is_active?: boolean }) =>
    apiClient.patch<Course>(`${A}/courses/${id}`, body),
  deleteCourse: (id: string) => apiClient.delete<void>(`${A}/courses/${id}`),

  offerings: (params: OfferingQuery = {}) => apiClient.get<Page<Offering>>(`${A}/offerings`, { params }),
  offering: (id: string) => apiClient.get<Offering>(`${A}/offerings/${id}`),
  createOffering: (body: { course_id: string; semester_id: string; professor_ids: string[]; primary_professor_id?: string; attendance_threshold?: number | null }) =>
    apiClient.post<Offering>(`${A}/offerings`, body),
  updateOffering: (id: string, body: { is_active?: boolean; attendance_threshold?: number | null }) => apiClient.patch<Offering>(`${A}/offerings/${id}`, body),
  setProfessors: (id: string, body: { professor_ids: string[]; primary_professor_id?: string }) =>
    apiClient.put<Offering>(`${A}/offerings/${id}/professors`, body),
  deleteOffering: (id: string) => apiClient.delete<void>(`${A}/offerings/${id}`),
  enrollments: (id: string, params: PageQuery = {}) => apiClient.get<Page<Enrollment>>(`${A}/offerings/${id}/enrollments`, { params }),
  enroll: (id: string, student_ids: string[]) =>
    apiClient.post<{ added: number; already_enrolled: number }>(`${A}/offerings/${id}/enrollments`, { student_ids }),
  unenroll: (id: string, studentId: string) => apiClient.delete<void>(`${A}/offerings/${id}/enrollments/${studentId}`),

  profiles: (params: ProfileQuery = {}) => apiClient.get<Page<AcademicProfile>>(`${A}/profiles`, { params }),
  upsertProfile: (userId: string, body: Partial<Omit<AcademicProfile, 'user_id' | 'email' | 'name' | 'role' | 'department' | 'updated_at'>> & { department_id?: string | null }) =>
    apiClient.put<AcademicProfile>(`${A}/profiles/${userId}`, body),

  importKinds: () => apiClient.get<ImportKindInfo[]>(`${A}/imports`),
  importTemplate: (kind: ImportKind) => apiClient.download(`${A}/imports/${kind}/template`, `${kind}-template.csv`),
  importCsv: (kind: ImportKind, file: File, dryRun: boolean) => {
    const form = new FormData();
    form.append('file', file);
    return apiClient.post<ImportReport>(`${A}/imports/${kind}/csv`, form, { params: { dry_run: dryRun } });
  },
};
