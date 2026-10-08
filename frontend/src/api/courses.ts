import { apiClient } from '@/core';
import type { Course, CourseInput, Page } from '@/types';

export interface CourseQuery {
  q?: string;
  semester?: string;
  active?: boolean;
  page?: number;
  size?: number;
}

export const coursesApi = {
  list: (params: CourseQuery) => apiClient.get<Page<Course>>('/courses', { params }),
  create: (body: CourseInput) => apiClient.post<Course>('/courses', body),
  update: (id: string, body: Partial<CourseInput & { is_active: boolean }>) => apiClient.patch<Course>(`/courses/${id}`, body),
  remove: (id: string) => apiClient.delete<void>(`/courses/${id}`),
};
