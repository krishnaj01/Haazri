import React, { useState } from 'react';

import { CredentialStatusBadge } from '@/components/attendance/StatusBadges';
import { ReasonModal } from '@/components/attendance/ReasonModal';
import { UserCell } from '@/components/attendance/UserCell';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { BaseModal } from '@/features/modals/components/BaseModal';
import { devicesApi } from '@/api';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useDeviceRegistration } from '@/hooks/useDeviceRegistration';
import { passkeysSupported } from '@/services/webauthn';
import { useToastStore } from '@/store';
import type { Credential } from '@/types';
import { formatDateTime, formatRelative, getIconComponent, toAppError } from '@/utils';

/** Registers this phone's passkey as the student's single attendance device. */
export const DeviceRegistration: React.FC<{ onRegistered?: () => void }> = ({ onRegistered }) => {
  const [label, setLabel] = useState('');
  const { addToast } = useToastStore();
  const { status, error, register, busy } = useDeviceRegistration();

  const submit = async () => {
    if (await register(label.trim())) {
      addToast({ message: 'This phone is now your attendance device.', variant: 'success' });
      onRegistered?.();
    }
  };

  return (
    <Card bordered>
      <CardBody>
        <CardTitle>{getIconComponent('Smartphone', 20)} Register this phone</CardTitle>
        <Typography variant="body2" className="text-base-content/70">
          Attendance can only be marked from one registered device, verified with your fingerprint, face or PIN.
        </Typography>
        {!passkeysSupported() ? (
          <Alert variant="error">Open this site in an up-to-date Chrome (Android) or Safari (iPhone) on the phone you’ll bring to class.</Alert>
        ) : (
          <div className="mt-2 space-y-4">
            <Input label="Device name" placeholder="e.g. Pixel 8" value={label} maxLength={120} onChange={(e) => setLabel(e.target.value)} />
            {error && <Alert variant="error">{error}</Alert>}
            <Button block size="lg" icon={getIconComponent('Fingerprint', 20)} loading={busy} onClick={submit}>
              {status === 'verifying' ? 'Saving…' : 'Register with biometrics'}
            </Button>
            <Typography variant="caption" className="block text-center text-base-content/50">
              Your fingerprint/face data never leaves the phone; only a public key is stored.
            </Typography>
          </div>
        )}
      </CardBody>
    </Card>
  );
};

interface TimelineProps {
  history: Credential[];
  devicesUsed: number;
  actions?: (credential: Credential) => React.ReactNode;
}

/** Every attendance device a student has registered (DaisyUI timeline), newest first. */
export const DeviceHistoryTimeline: React.FC<TimelineProps> = ({ history, devicesUsed, actions }) => {
  if (!history.length) {
    return (
      <Typography variant="body2" className="py-6 text-center text-base-content/60">
        No devices registered yet.
      </Typography>
    );
  }
  return (
    <div>
      <Typography variant="body2" className="mb-4 text-base-content/70">
        <span className="font-semibold text-base-content">{devicesUsed}</span> device{devicesUsed === 1 ? '' : 's'} used in total
      </Typography>
      <ul className="timeline timeline-vertical timeline-compact timeline-snap-icon">
        {history.map((c, i) => (
          <li key={c.id}>
            {i > 0 && <hr className={c.status === 'ACTIVE' ? 'bg-success' : ''} />}
            <div className={`timeline-middle ${c.status === 'ACTIVE' ? 'text-success' : 'text-base-content/40'}`}>
              {getIconComponent(c.status === 'ACTIVE' ? 'CheckCircle' : 'Ban', 18)}
            </div>
            <div className="timeline-end mb-6 w-full">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Typography variant="body2" className="font-semibold">
                      {c.device_label || 'Unnamed device'}
                    </Typography>
                    <CredentialStatusBadge status={c.status} />
                    {c.backed_up && <span className="badge badge-ghost badge-sm">synced passkey</span>}
                  </div>
                  <Typography variant="caption" className="block text-base-content/60">
                    Registered {formatDateTime(c.registered_at)}
                    {c.last_used_at && ` · last used ${formatRelative(c.last_used_at)}`}
                  </Typography>
                  {c.status === 'REVOKED' && (
                    <Typography variant="caption" className="block text-base-content/60">
                      Revoked {formatDateTime(c.revoked_at)}
                      {c.revocation_reason && ` — “${c.revocation_reason}”`}
                    </Typography>
                  )}
                </div>
                {actions?.(c)}
              </div>
            </div>
            {i < history.length - 1 && <hr />}
          </li>
        ))}
      </ul>
    </div>
  );
};

/** Reviewer view of one student's devices, with revoke + open-registration-window actions. */
export const DeviceHistoryModal: React.FC<{ studentId: string | null; onClose: () => void }> = ({ studentId, onClose }) => {
  const { addToast } = useToastStore();
  const { data, loading } = useApiQuery(`device-history:${studentId}`, () => devicesApi.history(studentId!), {
    enabled: Boolean(studentId),
    tags: ['devices'],
  });
  const [revoke, revoking] = useApiMutation(devicesApi.revoke, ['devices', 'deviceRequests']);
  const [openWindow, opening] = useApiMutation(devicesApi.openWindow, ['devices']);
  const [revoking_, setRevoking] = useState<Credential | null>(null);

  if (!studentId) return null;
  return (
    <>
      <BaseModal isOpen onClose={onClose} title="Device history" size="lg">
        {loading || !data ? (
          <div className="skeleton h-40 w-full" />
        ) : (
          <div className="space-y-5">
            <UserCell name={data.student.name} email={data.student.email} avatarUrl={data.student.avatar_url} />
            <DeviceHistoryTimeline
              history={data.history}
              devicesUsed={data.devices_used}
              actions={(c) =>
                c.status === 'ACTIVE' && (
                  <Button size="xs" variant="error" soft icon={getIconComponent('Ban', 14)} onClick={() => setRevoking(c)}>
                    Revoke
                  </Button>
                )
              }
            />
            {!data.active && (
              <Button
                block
                icon={getIconComponent('KeyRound', 18)}
                loading={opening}
                onClick={async () => {
                  try {
                    await openWindow(studentId, 'Opened from device history');
                    addToast({ message: 'The student can register a new device for 24 hours.', variant: 'success' });
                  } catch (e) {
                    addToast({ message: toAppError(e).message, variant: 'error' });
                  }
                }}
              >
                Allow new registration
              </Button>
            )}
          </div>
        )}
      </BaseModal>
      <ReasonModal
        isOpen={Boolean(revoking_)}
        onClose={() => setRevoking(null)}
        loading={revoking}
        title="Revoke this device?"
        message="The student will no longer be able to mark attendance from it."
        confirmText="Revoke device"
        variant="error"
        reason={{ label: 'Reason', required: true, placeholder: 'e.g. Phone reported lost' }}
        onConfirm={async (reason) => {
          try {
            await revoke(revoking_!.id, reason);
            addToast({ message: 'Device revoked', variant: 'success' });
            setRevoking(null);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      />
    </>
  );
};
