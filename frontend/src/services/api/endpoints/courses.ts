import { api, cleanParams } from '@/services/api/baseApi';
import type { Course, CourseInput, Page, PageQuery } from '@/types/api';

export interface CourseQuery extends PageQuery {
  q?: string;
  semester?: string;
  professor_id?: string;
  active?: boolean;
}

export const coursesApi = api.injectEndpoints({
  endpoints: (build) => ({
    courses: build.query<Page<Course>, CourseQuery>({
      query: (params) => ({ url: '/courses', params: cleanParams(params) }),
      providesTags: (result) => [
        'Course',
        ...(result?.items.map((c) => ({ type: 'Course' as const, id: c.id })) ?? []),
      ],
    }),
    createCourse: build.mutation<Course, CourseInput>({
      query: (body) => ({ url: '/courses', method: 'POST', body }),
      invalidatesTags: ['Course'],
    }),
    updateCourse: build.mutation<Course, { id: string } & Partial<CourseInput & { is_active: boolean }>>({
      query: ({ id, ...body }) => ({ url: `/courses/${id}`, method: 'PATCH', body }),
      invalidatesTags: (_r, _e, { id }) => ['Course', { type: 'Course', id }],
    }),
    deleteCourse: build.mutation<void, string>({
      query: (id) => ({ url: `/courses/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Course'],
    }),
  }),
});

export const { useCoursesQuery, useCreateCourseMutation, useUpdateCourseMutation, useDeleteCourseMutation } =
  coursesApi;
