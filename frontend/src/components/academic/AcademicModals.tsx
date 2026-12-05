import React from 'react';
import { useNavigate } from 'react-router-dom';

import { academicApi, adminApi, sessionsApi } from '@/api';
import { programOptions, rollNoOk, term, termLc } from '@/config/institution';
import { ATTENDANCE_THRESHOLD } from '@/config/runtime';
import { FormModal } from '@/features/modals/components/FormModal';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import type { AcademicProfile, Course, Department, Offering, Program, Semester } from '@/types';
import { toAppError } from '@/utils';


/** A form's optional % field: empty → null (use the global threshold). */
export const optionalPercent = (v: unknown): number | null => {
  const n = Number(v);
  return v === '' || v == null || !Number.isFinite(n) ? null : n;
};

/** Local calendar date as YYYY-MM-DD (DatePicker hands back Date objects). */
const isoDate = (d: unknown): string => {
  if (typeof d === 'string') return d.slice(0, 10);
  if (!(d instanceof Date) || Number.isNaN(d.getTime())) return '';
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};
const asDate = (s: string) => new Date(`${s}T00:00:00`);

/** Wraps a submit so failures toast and keep the modal open. */
function useSubmit() {
  const { addToast } = useToastStore();
  return async (run: () => Promise<unknown>, success: string) => {
    try {
      await run();
      addToast({ message: success, variant: 'success' });
    } catch (e) {
      addToast({ message: toAppError(e).message, variant: 'error' });
      throw e;
    }
  };
}

interface EditModal<T> {
  isOpen: boolean;
  onClose: () => void;
  /** Edit mode when provided. */
  item?: T | null;
}

// ---- departments ------------------------------------------------------------------------
export const DepartmentFormModal: React.FC<EditModal<Department>> = ({ isOpen, onClose, item }) => {
  const submit = useSubmit();
  const [create, creating] = useApiMutation(academicApi.createDepartment, ['departments']);
  const [update, updating] = useApiMutation(academicApi.updateDepartment, ['departments']);
  return (
    <FormModal
      key={item?.id ?? 'new'}
      isOpen={isOpen}
      onClose={onClose}
      title={item ? `Edit ${item.code}` : `New ${termLc('department')}`}
      columns={1}
      fields={[
        { type: 'input', name: 'code', label: 'Code', placeholder: 'CSE', required: true, disabled: Boolean(item) },
        { type: 'input', name: 'name', label: 'Name', placeholder: 'Computer Science and Engineering', required: true },
      ]}
      initialValues={item ? { code: item.code, name: item.name } : {}}
      submitText={item ? 'Save' : 'Create'}
      loading={creating || updating}
      onSubmit={(v: Record<string, string>) =>
        item
          ? submit(() => update(item.id, { name: v.name }), `${term('department')} updated`)
          : submit(() => create({ code: v.code, name: v.name }), `${term('department')} created`)
      }
    />
  );
};

// ---- semesters --------------------------------------------------------------------------
export const SemesterFormModal: React.FC<EditModal<Semester>> = ({ isOpen, onClose, item }) => {
  const submit = useSubmit();
  const [create, creating] = useApiMutation(academicApi.createSemester, ['semesters']);
  const [update, updating] = useApiMutation(academicApi.updateSemester, ['semesters']);
  return (
    <FormModal
      key={item?.id ?? 'new'}
      isOpen={isOpen}
      onClose={onClose}
      title={item ? `Edit ${item.code}` : `New ${termLc('semester')}`}
      columns={2}
      fields={[
        { type: 'input', name: 'code', label: 'Code', placeholder: '2026-MONSOON', required: true, disabled: Boolean(item) },
        { type: 'input', name: 'name', label: 'Name', placeholder: 'Monsoon 2026', required: true },
        { type: 'datePicker', name: 'start_date', label: 'Starts', required: true, format: 'YYYY-MM-DD' },
        { type: 'datePicker', name: 'end_date', label: 'Ends', required: true, format: 'YYYY-MM-DD' },
        ...(item ? [] : [{ type: 'toggle', name: 'is_current', label: `Make this the current ${termLc('semester')}`, gridCols: 2 }]),
      ]}
      initialValues={item ? { code: item.code, name: item.name, start_date: asDate(item.start_date), end_date: asDate(item.end_date) } : {}}
      submitText={item ? 'Save' : 'Create'}
      loading={creating || updating}
      onSubmit={(v: Record<string, unknown>) => {
        const dates = { start_date: isoDate(v.start_date), end_date: isoDate(v.end_date) };
        return item
          ? submit(() => update(item.id, { name: String(v.name), ...dates }), `${term('semester')} updated`)
          : submit(
              () => create({ code: String(v.code), name: String(v.name), ...dates, is_current: Boolean(v.is_current) }),
              `${term('semester')} created`,
            );
      }}
    />
  );
};

// ---- course catalog ---------------------------------------------------------------------
function useDepartmentOptions(enabled: boolean) {
  const { data } = useApiQuery('departments:all', () => academicApi.departments({ size: 100 }), { enabled, tags: ['departments'] });
  return [{ value: '', label: `No ${termLc('department')}` }, ...(data?.items ?? []).map((d) => ({ value: d.id, label: `${d.code} · ${d.name}` }))];
}

export const CourseFormModal: React.FC<EditModal<Course>> = ({ isOpen, onClose, item }) => {
  const submit = useSubmit();
  const departments = useDepartmentOptions(isOpen);
  const [create, creating] = useApiMutation(academicApi.createCourse, ['courses']);
  const [update, updating] = useApiMutation(academicApi.updateCourse, ['courses', 'offerings']);
  return (
    <FormModal
      key={`${item?.id ?? 'new'}:${departments.length}`}
      isOpen={isOpen}
      onClose={onClose}
      title={item ? `Edit ${item.code}` : 'New catalog course'}
      columns={2}
      fields={[
        { type: 'input', name: 'code', label: 'Course code', placeholder: 'CS301', required: true, disabled: Boolean(item) },
        { type: 'input', name: 'credits', label: 'Credits', inputType: 'number', min: 0, max: 40, placeholder: '4' },
        { type: 'input', name: 'name', label: 'Course name', placeholder: 'Distributed Systems', required: true, gridCols: 2 },
        { type: 'select', name: 'department_id', label: term('department'), options: departments, gridCols: 2 },
      ]}
      initialValues={
        item
          ? { code: item.code, name: item.name, credits: item.credits ?? '', department_id: item.department?.id ?? '' }
          : {}
      }
      submitText={item ? 'Save' : 'Create'}
      loading={creating || updating}
      onSubmit={(v: Record<string, string>) => {
        const body = {
          name: v.name,
          department_id: v.department_id || null,
          credits: v.credits === '' || v.credits === undefined ? null : Number(v.credits),
        };
        return item
          ? submit(() => update(item.id, body), 'Course updated')
          : submit(() => create({ code: v.code, ...body }), 'Course created');
      }}
    />
  );
};

// ---- offerings --------------------------------------------------------------------------
function useProfessorOptions(enabled: boolean) {
  const { data } = useApiQuery(
    'professors:active',
    () => adminApi.users({ role: 'PROFESSOR', status: 'ACTIVE', size: 100 }),
    { enabled, tags: ['users'] },
  );
  return (data?.items ?? []).map((p) => ({ value: p.id, label: `${p.name} (${p.email})` }));
}

export const OfferingFormModal: React.FC<{ isOpen: boolean; onClose: () => void; defaultSemesterId?: string }> = ({
  isOpen,
  onClose,
  defaultSemesterId,
}) => {
  const submit = useSubmit();
  const professors = useProfessorOptions(isOpen);
  const { data: courses } = useApiQuery('courses:active-all', () => academicApi.courses({ active: true, size: 100 }), {
    enabled: isOpen,
    tags: ['courses'],
  });
  const { data: semesters } = useApiQuery('semesters:all', () => academicApi.semesters({ size: 100 }), {
    enabled: isOpen,
    tags: ['semesters'],
  });
  const [create, creating] = useApiMutation(academicApi.createOffering, ['offerings', 'courses']);
  return (
    <FormModal
      key={`${courses?.items.length ?? 0}:${semesters?.items.length ?? 0}:${professors.length}:${defaultSemesterId ?? ''}`}
      isOpen={isOpen}
      onClose={onClose}
      title="Offer a course"
      columns={1}
      fields={[
        {
          type: 'select',
          name: 'semester_id',
          label: term('semester'),
          required: true,
          options: (semesters?.items ?? []).map((s) => ({ value: s.id, label: `${s.name}${s.is_current ? ' (current)' : ''}` })),
        },
        {
          type: 'select',
          name: 'course_id',
          label: 'Course',
          required: true,
          options: (courses?.items ?? []).map((c) => ({ value: c.id, label: `${c.code} · ${c.name}` })),
        },
        {
          type: 'multiSelect',
          name: 'professor_ids',
          label: term('professors'),
          required: true,
          options: professors,
          helperText: `The first one becomes the primary ${termLc('professor')} (change it later on the offering page).`,
        },
        {
          type: 'input',
          name: 'attendance_threshold',
          label: 'Required attendance % (optional)',
          inputType: 'number',
          min: 1,
          max: 100,
          placeholder: String(ATTENDANCE_THRESHOLD),
          helperText: `Leave empty to use the institute default (${ATTENDANCE_THRESHOLD}%).`,
        },
      ]}
      initialValues={{ semester_id: defaultSemesterId ?? '' }}
      submitText="Create offering"
      loading={creating}
      onSubmit={(v: Record<string, unknown>) =>
        submit(
          () =>
            create({
              course_id: String(v.course_id),
              semester_id: String(v.semester_id),
              professor_ids: (v.professor_ids as string[]) ?? [],
              attendance_threshold: optionalPercent(v.attendance_threshold),
            }),
          'Offering created',
        )
      }
    />
  );
};

export const OfferingProfessorsModal: React.FC<{ isOpen: boolean; onClose: () => void; offering: Offering }> = ({
  isOpen,
  onClose,
  offering,
}) => {
  const submit = useSubmit();
  const professors = useProfessorOptions(isOpen);
  const [save, saving] = useApiMutation(academicApi.setProfessors, ['offerings']);
  const primary = offering.professors.find((p) => p.is_primary)?.id ?? '';
  return (
    <FormModal
      key={`${offering.id}:${professors.length}`}
      isOpen={isOpen}
      onClose={onClose}
      title={`${term('professors')} · ${offering.course.code}`}
      columns={1}
      fields={[
        { type: 'multiSelect', name: 'professor_ids', label: term('professors'), required: true, options: professors },
        {
          type: 'select',
          name: 'primary_professor_id',
          label: `Primary ${termLc('professor')}`,
          options: professors,
          helperText: `Must be one of the selected ${termLc('professors')}.`,
        },
      ]}
      initialValues={{ professor_ids: offering.professors.map((p) => p.id), primary_professor_id: primary }}
      submitText="Save"
      loading={saving}
      onSubmit={(v: Record<string, unknown>) => {
        const ids = (v.professor_ids as string[]) ?? [];
        const chosen = String(v.primary_professor_id ?? '');
        return submit(
          () => save(offering.id, { professor_ids: ids, primary_professor_id: ids.includes(chosen) ? chosen : undefined }),
          `${term('professors')} updated`,
        );
      }}
    />
  );
};

/** Admin: the offering's own required attendance %, or back to the institute default. */
export const OfferingThresholdModal: React.FC<{ isOpen: boolean; onClose: () => void; offering: Offering }> = ({
  isOpen,
  onClose,
  offering,
}) => {
  const submit = useSubmit();
  const [save, saving] = useApiMutation(academicApi.updateOffering, ['offerings', 'stats']);
  return (
    <FormModal
      key={`${offering.id}:${offering.attendance_threshold ?? ''}`}
      isOpen={isOpen}
      onClose={onClose}
      title={`Required attendance · ${offering.course.code}`}
      columns={1}
      fields={[
        {
          type: 'input',
          name: 'attendance_threshold',
          label: 'Required attendance %',
          inputType: 'number',
          min: 1,
          max: 100,
          placeholder: String(ATTENDANCE_THRESHOLD),
          helperText: `Leave empty to use the institute default (${ATTENDANCE_THRESHOLD}%).`,
        },
      ]}
      initialValues={{ attendance_threshold: offering.attendance_threshold ?? '' }}
      submitText="Save"
      loading={saving}
      onSubmit={(v: Record<string, unknown>) =>
        submit(() => save(offering.id, { attendance_threshold: optionalPercent(v.attendance_threshold) }), 'Requirement saved')
      }
    />
  );
};

// ---- profiles ---------------------------------------------------------------------------
export const ProfileFormModal: React.FC<{ isOpen: boolean; onClose: () => void; profile: AcademicProfile | null }> = ({
  isOpen,
  onClose,
  profile,
}) => {
  const submit = useSubmit();
  const departments = useDepartmentOptions(isOpen);
  const [save, saving] = useApiMutation(academicApi.upsertProfile, ['profiles']);
  if (!profile) return null;
  const student = profile.role === 'STUDENT';
  return (
    <FormModal
      key={`${profile.user_id}:${departments.length}`}
      isOpen={isOpen}
      onClose={onClose}
      title={`Edit ${profile.name}`}
      columns={2}
      fields={[
        { type: 'select', name: 'department_id', label: student ? `${term('department')} (branch)` : term('department'), options: departments, gridCols: 2 },
        ...(student
          ? [
              {
                type: 'input',
                name: 'roll_no',
                label: term('roll_no'),
                required: true,
                validate: (v: string) => (rollNoOk(v) ? null : `Doesn't match the ${termLc('roll_no')} format`),
              },
              { type: 'select', name: 'program', label: 'Program', required: true, options: programOptions() },
              { type: 'input', name: 'batch_year', label: 'Batch (year of admission)', inputType: 'number', min: 1990, max: 2100, required: true },
            ]
          : [{ type: 'input', name: 'designation', label: 'Designation', placeholder: `Assistant ${term('professor')}`, gridCols: 2 }]),
      ]}
      initialValues={{
        department_id: profile.department?.id ?? '',
        roll_no: profile.roll_no ?? '',
        program: profile.program ?? '',
        batch_year: profile.batch_year ?? '',
        designation: profile.designation ?? '',
      }}
      submitText="Save"
      loading={saving}
      onSubmit={(v: Record<string, string>) =>
        submit(
          () =>
            save(
              profile.user_id,
              student
                ? {
                    department_id: v.department_id || null,
                    roll_no: v.roll_no,
                    program: v.program as Program,
                    batch_year: Number(v.batch_year),
                  }
                : { department_id: v.department_id || null, designation: v.designation || null },
            ),
          'Profile saved',
        )
      }
    />
  );
};

// ---- lectures ---------------------------------------------------------------------------
/** Professor: create + start a lecture in one step, then jump to the projector screen. */
export const StartLectureModal: React.FC<{ isOpen: boolean; onClose: () => void; defaultOfferingId?: string }> = ({
  isOpen,
  onClose,
  defaultOfferingId,
}) => {
  const navigate = useNavigate();
  const submit = useSubmit();
  const { data: offerings } = useApiQuery(
    'offerings:mine-active',
    () => academicApi.offerings({ active: true, size: 100 }),
    { enabled: isOpen, tags: ['offerings'] },
  );
  const [start, starting] = useApiMutation(async (offeringId: string, openToAll: boolean) => {
    const session = await sessionsApi.create(offeringId, openToAll);
    return sessionsApi.transition(session.id, 'start');
  }, ['sessions']);

  return (
    <FormModal
      key={`${defaultOfferingId ?? ''}:${offerings?.items.length ?? 0}`}
      isOpen={isOpen}
      onClose={onClose}
      title="Start a lecture"
      columns={1}
      fields={[
        {
          type: 'select',
          name: 'offering_id',
          label: 'Course',
          required: true,
          options: (offerings?.items ?? []).map((o) => ({
            value: o.id,
            label: `${o.course.code} · ${o.course.name} (${o.semester.name})`,
          })),
        },
        {
          type: 'toggle',
          name: 'open_to_all',
          label: `Open to all ${termLc('students')}`,
          helperText: `Off: only ${termLc('students')} enrolled in this course can mark attendance.`,
        },
      ]}
      initialValues={{ offering_id: defaultOfferingId ?? '', open_to_all: false }}
      submitText="Start lecture"
      loading={starting}
      onSubmit={async (v: Record<string, unknown>) => {
        let id = '';
        await submit(async () => {
          id = (await start(String(v.offering_id), Boolean(v.open_to_all))).id;
        }, `Lecture started — ${termLc('students')} can scan now.`);
        navigate(`/professor/sessions/${id}/live`);
      }}
    />
  );
};
