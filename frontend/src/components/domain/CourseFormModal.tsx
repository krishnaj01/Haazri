import { useMemo, useState } from 'react';

import { Button, Form, FormField, Input, Modal, Select, useToast } from '@/components/ui';
import { useUsersQuery } from '@/services/api/endpoints/admin';
import { useCreateCourseMutation, useUpdateCourseMutation } from '@/services/api/endpoints/courses';
import type { Course, CourseInput } from '@/types/api';
import { toAppError } from '@/utils/errors';

interface CourseFormModalProps {
  open: boolean;
  onClose: () => void;
  /** Edit mode when provided. */
  course?: Course | null;
}

const EMPTY: CourseInput = { code: '', name: '', semester: '', professor_id: '' };

function validate(v: CourseInput): Partial<Record<keyof CourseInput, string>> {
  const errors: Partial<Record<keyof CourseInput, string>> = {};
  if (!/^[A-Za-z0-9\-_ ]{2,32}$/.test(v.code.trim())) errors.code = 'Use 2–32 letters, digits, - or _.';
  if (v.name.trim().length < 2) errors.name = 'Enter the course name.';
  if (v.semester.trim().length < 2) errors.semester = 'Enter the semester, e.g. 2026-ODD.';
  if (!v.professor_id) errors.professor_id = 'Choose a professor.';
  return errors;
}

export function CourseFormModal(props: CourseFormModalProps) {
  // Remount per opening (and per course) so the form starts from the right values.
  return props.open ? <CourseForm key={props.course?.id ?? 'new'} {...props} /> : null;
}

function CourseForm({ open, onClose, course }: CourseFormModalProps) {
  const toast = useToast();
  const [values, setValues] = useState<CourseInput>(() =>
    course ? { code: course.code, name: course.name, semester: course.semester, professor_id: course.professor_id } : EMPTY,
  );
  const [submitted, setSubmitted] = useState(false);
  const [create, creating] = useCreateCourseMutation();
  const [update, updating] = useUpdateCourseMutation();
  const { data: professors } = useUsersQuery({ role: 'PROFESSOR', status: 'ACTIVE', size: 100 }, { skip: !open });

  const professorOptions = useMemo(
    () => (professors?.items ?? []).map((p) => ({ value: p.id, label: `${p.name} (${p.email})` })),
    [professors],
  );
  const errors = submitted ? validate(values) : {};
  const set = (key: keyof CourseInput) => (value: string) => setValues((v) => ({ ...v, [key]: value }));

  const submit = async () => {
    setSubmitted(true);
    if (Object.keys(validate(values)).length) return;
    try {
      if (course) {
        await update({ id: course.id, name: values.name, semester: values.semester, professor_id: values.professor_id }).unwrap();
        toast.success('Course updated');
      } else {
        await create({ ...values, code: values.code.trim() }).unwrap();
        toast.success('Course created');
      }
      onClose();
    } catch (e) {
      toast.error('Could not save course', toAppError(e).message);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={course ? `Edit ${course.code}` : 'New course'}
      description="Courses are assigned to one approved professor."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={creating.isLoading || updating.isLoading} onClick={submit}>
            {course ? 'Save changes' : 'Create course'}
          </Button>
        </>
      }
    >
      <Form onSubmit={submit}>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Course code" required error={errors.code}>
            <Input value={values.code} disabled={Boolean(course)} placeholder="CS301" onChange={(e) => set('code')(e.target.value)} />
          </FormField>
          <FormField label="Semester" required error={errors.semester}>
            <Input value={values.semester} placeholder="2026-ODD" onChange={(e) => set('semester')(e.target.value)} />
          </FormField>
        </div>
        <FormField label="Course name" required error={errors.name}>
          <Input value={values.name} placeholder="Distributed Systems" onChange={(e) => set('name')(e.target.value)} />
        </FormField>
        <FormField label="Professor" required error={errors.professor_id} hint={!professorOptions.length ? 'No approved professors yet.' : undefined}>
          <Select options={professorOptions} placeholder="Select a professor" value={values.professor_id} onValueChange={set('professor_id')} />
        </FormField>
      </Form>
    </Modal>
  );
}
