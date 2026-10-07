import { useState } from 'react';
import { HiOutlinePlay } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { Button, Callout, Form, FormField, Input, Modal, Select, useToast } from '@/components/ui';
import { useCoursesQuery } from '@/services/api/endpoints/courses';
import { useCreateSessionMutation, useTransitionSessionMutation } from '@/services/api/endpoints/sessions';
import { toAppError } from '@/utils/errors';

interface StartLectureModalProps {
  open: boolean;
  onClose: () => void;
  defaultCourseId?: string;
}

/** Create + start a lecture in one step, then jump to the full-screen QR. */
export function StartLectureModal(props: StartLectureModalProps) {
  return props.open ? <StartLectureForm {...props} /> : null;
}

function StartLectureForm({ open, onClose, defaultCourseId }: StartLectureModalProps) {
  const navigate = useNavigate();
  const toast = useToast();
  const [courseId, setCourseId] = useState(defaultCourseId ?? '');
  const [room, setRoom] = useState('');
  const [error, setError] = useState<string | null>(null);
  const { data: courses } = useCoursesQuery({ active: true, size: 100 }, { skip: !open });
  const [create, creating] = useCreateSessionMutation();
  const [transition, starting] = useTransitionSessionMutation();

  const submit = async () => {
    if (!courseId) return setError('Choose a course.');
    try {
      const session = await create({ course_id: courseId, room: room.trim() || undefined }).unwrap();
      await transition({ id: session.id, action: 'start' }).unwrap();
      toast.success('Lecture started', 'Students can scan the QR now.');
      onClose();
      navigate(`/professor/sessions/${session.id}/live`);
    } catch (e) {
      setError(toAppError(e).message);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Start a lecture"
      description="The check-in QR appears immediately and rotates every few seconds."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button icon={HiOutlinePlay} loading={creating.isLoading || starting.isLoading} onClick={submit}>
            Start lecture
          </Button>
        </>
      }
    >
      <Form onSubmit={submit}>
        <FormField label="Course" required>
          <Select
            options={(courses?.items ?? []).map((c) => ({ value: c.id, label: `${c.code} · ${c.name}` }))}
            placeholder="Select a course"
            value={courseId}
            onValueChange={setCourseId}
          />
        </FormField>
        <FormField label="Room" hint="Optional, shown in reports.">
          <Input value={room} maxLength={64} placeholder="LH-101" onChange={(e) => setRoom(e.target.value)} />
        </FormField>
        {error && <Callout tone="danger">{error}</Callout>}
      </Form>
    </Modal>
  );
}
