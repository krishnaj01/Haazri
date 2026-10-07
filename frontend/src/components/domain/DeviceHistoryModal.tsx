import { HiOutlineKey, HiOutlineNoSymbol } from 'react-icons/hi2';

import { DeviceHistoryTimeline } from '@/components/domain/DeviceHistoryTimeline';
import { UserCell } from '@/components/domain/UserCell';
import { Button, ConfirmDialog, Modal, Skeleton, useToast } from '@/components/ui';
import { useDisclosure } from '@/hooks/useDisclosure';
import {
  useOpenRegistrationWindowMutation,
  useRevokeDeviceMutation,
  useStudentDeviceHistoryQuery,
} from '@/services/api/endpoints/devices';
import type { Credential } from '@/types/api';
import { toAppError } from '@/utils/errors';

interface DeviceHistoryModalProps {
  studentId: string | null;
  onClose: () => void;
}

/** Reviewer view of one student's devices, with revoke + open-registration-window actions. */
export function DeviceHistoryModal({ studentId, onClose }: DeviceHistoryModalProps) {
  const toast = useToast();
  const { data, isLoading } = useStudentDeviceHistoryQuery(studentId ?? '', { skip: !studentId });
  const [revoke, revoking] = useRevokeDeviceMutation();
  const [openWindow, opening] = useOpenRegistrationWindowMutation();
  const revokeDialog = useDisclosure<Credential>();

  const doRevoke = async (reason: string) => {
    if (!revokeDialog.payload || !studentId) return;
    try {
      await revoke({ credentialId: revokeDialog.payload.id, reason, studentId }).unwrap();
      toast.success('Device revoked');
      revokeDialog.close();
    } catch (e) {
      toast.error('Could not revoke', toAppError(e).message);
    }
  };

  const doOpenWindow = async () => {
    if (!studentId) return;
    try {
      await openWindow({ student_id: studentId, reason: 'Opened from device history' }).unwrap();
      toast.success('Registration window opened', 'The student can register a new device for the next 24 hours.');
    } catch (e) {
      toast.error('Could not open window', toAppError(e).message);
    }
  };

  return (
    <>
      <Modal
        open={Boolean(studentId)}
        onClose={onClose}
        size="lg"
        title="Device history"
        description={data && <UserCell name={data.student.name} email={data.student.email} avatarUrl={data.student.avatar_url} />}
        footer={
          data && !data.active ? (
            <Button icon={HiOutlineKey} loading={opening.isLoading} onClick={doOpenWindow}>
              Allow new registration
            </Button>
          ) : undefined
        }
      >
        {isLoading || !data ? (
          <Skeleton className="h-40" />
        ) : (
          <DeviceHistoryTimeline
            history={data.history}
            devicesUsed={data.devices_used}
            actions={(c) =>
              c.status === 'ACTIVE' && (
                <Button size="sm" variant="danger-soft" icon={HiOutlineNoSymbol} onClick={() => revokeDialog.open(c)}>
                  Revoke
                </Button>
              )
            }
          />
        )}
      </Modal>
      <ConfirmDialog
        open={revokeDialog.isOpen}
        onClose={revokeDialog.close}
        onConfirm={doRevoke}
        loading={revoking.isLoading}
        title="Revoke this device?"
        description="The student will no longer be able to mark attendance from it."
        confirmLabel="Revoke device"
        variant="danger"
        reason={{ label: 'Reason', required: true, placeholder: 'e.g. Phone reported lost' }}
      />
    </>
  );
}
