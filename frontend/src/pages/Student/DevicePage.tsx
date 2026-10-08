import { useState } from 'react';
import { HiOutlineArrowPath, HiOutlineCheckBadge, HiOutlineClock, HiOutlineKey } from 'react-icons/hi2';
import { useNavigate } from 'react-router';

import { DeviceHistoryTimeline } from '@/components/domain/DeviceHistoryTimeline';
import { DeviceRegistration } from '@/components/domain/DeviceRegistration';
import { CredentialStatusBadge, DeviceRequestStatusBadge } from '@/components/domain/StatusBadges';
import { PageHeader } from '@/components/layout/PageHeader';
import {
  Button,
  Callout,
  Card,
  CardHeader,
  DescriptionList,
  Form,
  FormField,
  Select,
  Skeleton,
  Textarea,
  useToast,
} from '@/components/ui';
import { useMeQuery } from '@/services/api/endpoints/auth';
import {
  useDeviceReviewersQuery,
  useMyDevicesQuery,
  useRequestDeviceChangeMutation,
} from '@/services/api/endpoints/devices';
import { toAppError } from '@/utils/errors';
import { formatDateTime, formatRelative } from '@/utils/format';

function ChangeRequestForm() {
  const toast = useToast();
  const [reason, setReason] = useState('');
  const [reviewerId, setReviewerId] = useState('');
  const [touched, setTouched] = useState(false);
  const { data: reviewers, isLoading: loadingReviewers } = useDeviceReviewersQuery();
  const [request, { isLoading }] = useRequestDeviceChangeMutation();
  const invalidReason = reason.trim().length < 5;

  const submit = async () => {
    setTouched(true);
    if (invalidReason || !reviewerId) return;
    try {
      const sent = await request({ reason: reason.trim(), reviewer_id: reviewerId }).unwrap();
      toast.success('Request sent', `${sent.reviewer?.name ?? 'Your reviewer'} will review it.`);
      setReason('');
      setReviewerId('');
      setTouched(false);
    } catch (e) {
      toast.error('Could not send request', toAppError(e).message);
    }
  };

  return (
    <Form onSubmit={submit}>
      <FormField
        label="Send to"
        required
        hint="Only this person will see your request."
        error={touched && !reviewerId ? 'Choose who should review your request.' : null}
      >
        <Select
          options={(reviewers ?? []).map((r) => ({
            value: r.id,
            label: `${r.name} (${r.role === 'ADMIN' ? 'Admin' : 'Professor'})`,
          }))}
          placeholder={loadingReviewers ? 'Loading reviewers…' : 'Choose a professor or admin'}
          value={reviewerId}
          onValueChange={setReviewerId}
        />
      </FormField>
      <FormField label="Why do you need to change device?" required error={touched && invalidReason ? 'Please explain in a few words.' : null}>
        <Textarea value={reason} maxLength={500} placeholder="e.g. My phone was stolen / I bought a new phone" onChange={(e) => setReason(e.target.value)} />
      </FormField>
      <Button type="submit" variant="secondary" icon={HiOutlineArrowPath} loading={isLoading} className="self-start">
        Request device change
      </Button>
    </Form>
  );
}

export default function DevicePage() {
  const navigate = useNavigate();
  const { data, isLoading, refetch } = useMyDevicesQuery();
  const { refetch: refetchMe } = useMeQuery();

  return (
    <>
      <PageHeader title="My device" description="The one phone you use to mark attendance." />
      {isLoading || !data ? (
        <Skeleton className="h-64" />
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="flex flex-col gap-6 lg:col-span-3">
            {data.can_register ? (
              <>
                {data.open_window && (
                  <Callout tone="info" icon={HiOutlineKey} title="You can register a new device">
                    Registration window open until {formatDateTime(data.open_window.expires_at)}.
                  </Callout>
                )}
                <DeviceRegistration
                  onRegistered={() => {
                    void refetch();
                    void refetchMe().then(() => navigate('/student'));
                  }}
                />
              </>
            ) : data.active ? (
              <Card>
                <CardHeader title="Registered device" actions={<CredentialStatusBadge status={data.active.status} />} />
                <DescriptionList
                  items={[
                    { label: 'Name', value: data.active.device_label || 'Unnamed device' },
                    { label: 'Registered', value: formatDateTime(data.active.registered_at) },
                    { label: 'Last used', value: data.active.last_used_at ? formatRelative(data.active.last_used_at) : 'Not yet' },
                    { label: 'Passkey type', value: data.active.backed_up ? 'Synced passkey' : 'Device-bound' },
                  ]}
                />
                <Callout tone="success" icon={HiOutlineCheckBadge} className="mt-5">
                  Only this device can mark your attendance.
                </Callout>
              </Card>
            ) : (
              <Callout tone="warning" title="Your device was revoked">
                Ask a professor or admin to open a registration window, or request a device change below.
              </Callout>
            )}

            {!data.can_register && (
              <Card>
                <CardHeader title="Changing phones?" description="Pick the professor or admin who should review it. Your current device keeps working until approved." />
                {data.pending_request ? (
                  <Callout tone="info" icon={HiOutlineClock} title="Request pending" action={<DeviceRequestStatusBadge status="PENDING" />}>
                    Waiting on {data.pending_request.reviewer?.name ?? 'a reviewer'} · sent {formatRelative(data.pending_request.created_at)} — “
                    {data.pending_request.reason}”
                  </Callout>
                ) : (
                  <ChangeRequestForm />
                )}
              </Card>
            )}
          </div>

          <Card className="lg:col-span-2">
            <CardHeader title="Device history" />
            <DeviceHistoryTimeline history={data.history} devicesUsed={data.devices_used} />
          </Card>
        </div>
      )}
    </>
  );
}
