import React from 'react';
import { useNavigate } from 'react-router-dom';

import { FormModal } from '@/features/modals/components/FormModal';
import { adminApi, coursesApi, sessionsApi } from '@/api';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { Course } from '@/types';
import { toAppError } from '@/utils';

interface CourseFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  /** Edit mode when provided. */
  course?: Course | null;
}

/** Admin: create / edit a course (code, name, semester, professor) with the template's FormModal. */
export const CourseFormModal: React.FC<CourseFormModalProps> = ({ isOpen, onClose, course }) => {
  const { addToast } = useToastStore();
  const { data: professors } = useApiQuery(
    'professors:active',
    () => adminApi.users({ role: 'PROFESSOR', status: 'ACTIVE', size: 100 }),
    { enabled: isOpen, tags: ['users'] },
  );
  const [create, creating] = useApiMutation(coursesApi.create, ['courses']);
  const [update, updating] = useApiMutation(coursesApi.update, ['courses']);

  const fields = [
    { type: 'input', name: 'code', label: 'Course code', placeholder: 'CS301', required: true, disabled: Boolean(course), gridCols: 1 },
    { type: 'input', name: 'semester', label: 'Semester', placeholder: '2026-ODD', required: true, gridCols: 1 },
    { type: 'input', name: 'name', label: 'Course name', placeholder: 'Distributed Systems', required: true, gridCols: 2 },
    {
      type: 'select',
      name: 'professor_id',
      label: 'Professor',
      required: true,
      gridCols: 2,
      options: (professors?.items ?? []).map((p) => ({ value: p.id, label: `${p.name} (${p.email})` })),
      helperText: professors && !professors.items.length ? 'No approved professors yet.' : undefined,
    },
  ];

  const onSubmit = async (values: Record<string, string>) => {
    if (!/^[A-Za-z0-9\-_ ]{2,32}$/.test((values.code ?? '').trim())) {
      addToast({ message: 'Course code: 2–32 letters, digits, - or _.', variant: 'warning' });
      throw new Error('invalid code');
    }
    try {
      if (course) {
        await update(course.id, { name: values.name, semester: values.semester, professor_id: values.professor_id });
        addToast({ message: 'Course updated', variant: 'success' });
      } else {
        await create({ code: values.code.trim(), name: values.name, semester: values.semester, professor_id: values.professor_id });
        addToast({ message: 'Course created', variant: 'success' });
      }
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
      throw e;
    }
  };

  return (
    <FormModal
      key={`${course?.id ?? 'new'}:${professors?.items.length ?? 0}`}
      isOpen={isOpen}
      onClose={onClose}
      title={course ? `Edit ${course.code}` : 'New course'}
      fields={fields}
      columns={2}
      initialValues={course ? { code: course.code, name: course.name, semester: course.semester, professor_id: course.professor_id } : {}}
      submitText={course ? 'Save changes' : 'Create course'}
      loading={creating || updating}
      onSubmit={onSubmit}
    />
  );
};

/** Professor: create + start a lecture in one step, then jump to the projector screen. */
export const StartLectureModal: React.FC<{ isOpen: boolean; onClose: () => void; defaultCourseId?: string }> = ({
  isOpen,
  onClose,
  defaultCourseId,
}) => {
  const navigate = useNavigate();
  const { addToast } = useToastStore();
  const { data: courses } = useApiQuery('courses:active', () => coursesApi.list({ active: true, size: 100 }), {
    enabled: isOpen,
    tags: ['courses'],
  });
  const [start, starting] = useApiMutation(async (courseId: string, room?: string) => {
    const session = await sessionsApi.create(courseId, room);
    return sessionsApi.transition(session.id, 'start');
  }, ['sessions']);

  return (
    <FormModal
      key={`${defaultCourseId ?? ''}:${courses?.items.length ?? 0}`}
      isOpen={isOpen}
      onClose={onClose}
      title="Start a lecture"
      columns={1}
      fields={[
        {
          type: 'select',
          name: 'course_id',
          label: 'Course',
          required: true,
          options: (courses?.items ?? []).map((c) => ({ value: c.id, label: `${c.code} · ${c.name}` })),
        },
        { type: 'input', name: 'room', label: 'Room', placeholder: 'LH-101', helperText: 'Optional, shown in reports.' },
      ]}
      initialValues={{ course_id: defaultCourseId ?? '' }}
      submitText="Start lecture"
      loading={starting}
      onSubmit={async (values: Record<string, string>) => {
        try {
          const session = await start(values.course_id, values.room?.trim() || undefined);
          addToast({ message: 'Lecture started — students can scan now.', variant: 'success' });
          navigate(`/professor/sessions/${session.id}/live`);
        } catch (e) {
          addToast({ message: toAppError(e).message, variant: 'error' });
          throw e;
        }
      }}
    />
  );
};
