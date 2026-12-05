import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { devicesApi } from '@/api';
import { CredentialStatusBadge, DeviceHistoryTimeline, DeviceRegistration, PageHeader } from '@/components/attendance';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { Card, CardBody, CardTitle } from '@/components/ui/Card';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { term, termLc } from '@/config/institution';
import { useApiMutation, useApiQuery } from '@/hooks/useApiQuery';
import { useToastStore } from '@/store';
import { formatDateTime, formatRelative, getIconComponent, toAppError } from '@/utils';

function ChangeRequestForm() {
  const { addToast } = useToastStore();
  const [reason, setReason] = useState('');
  const [reviewerId, setReviewerId] = useState('');
  const [touched, setTouched] = useState(false);
  const { data: reviewers, loading: loadingReviewers } = useApiQuery('devices:reviewers', devicesApi.reviewers);
  const [request, pending] = useApiMutation(devicesApi.requestChange, ['devices']);
  const invalidReason = reason.trim().length < 5;
  const reviewer = reviewers?.find((r) => r.id === reviewerId);

  return (
    <div className="space-y-3">
      <Select
        label="Send to"
        placeholder={loadingReviewers ? 'Loading reviewers…' : `Choose a ${termLc('professor')} or admin`}
        value={reviewerId}
        onChange={(v) => setReviewerId(String(v))}
        options={(reviewers ?? []).map((r) => ({
          value: r.id,
          label: `${r.name} (${r.role === 'ADMIN' ? 'Admin' : term('professor')})`,
        }))}
        error={touched && !reviewerId ? 'Choose who should review your request.' : undefined}
        helperText="Only this person will see your request."
      />
      <Textarea
        label="Why do you need to change device?"
        placeholder="e.g. My phone was stolen / I bought a new phone"
        value={reason}
        maxLength={500}
        onChange={(e) => setReason(e.target.value)}
        error={touched && invalidReason ? 'Please explain in a few words.' : undefined}
      />
      <Button
        variant="primary"
        outline
        loading={pending}
        icon={getIconComponent('RefreshCw', 16)}
        onClick={async () => {
          setTouched(true);
          if (invalidReason || !reviewerId) return;
          try {
            await request(reason.trim(), reviewerId);
            addToast({ message: `Request sent to ${reviewer?.name ?? 'the reviewer'}.`, variant: 'success' });
            setReason('');
            setReviewerId('');
            setTouched(false);
          } catch (e) {
            addToast({ message: toAppError(e).message, variant: 'error' });
          }
        }}
      >
        Request device change
      </Button>
    </div>
  );
}

export default function DevicePage() {
  const navigate = useNavigate();
  const { data, loading } = useApiQuery('devices:mine', devicesApi.mine, { tags: ['devices'] });

  return (
    <div className="p-4 sm:p-6">
      <PageHeader title="My device" description="The one phone you use to mark attendance." />
      {loading || !data ? (
        <div className="skeleton h-64 w-full" />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
          <div className="flex flex-col gap-6 lg:col-span-3">
            {data.can_register ? (
              <>
                {data.open_window && (
                  <Alert variant="info" icon={getIconComponent('KeyRound', 20)}>
                    You can register a new device until {formatDateTime(data.open_window.expires_at)}.
                  </Alert>
                )}
                <DeviceRegistration onRegistered={() => navigate('/student')} />
              </>
            ) : data.active ? (
              <Card bordered className="shadow-sm">
                <CardBody>
                  <div className="flex items-center justify-between">
                    <CardTitle>{getIconComponent('Smartphone', 20)} Registered device</CardTitle>
                    <CredentialStatusBadge status={data.active.status} />
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {[
                      ['Name', data.active.device_label || 'Unnamed device'],
                      ['Registered', formatDateTime(data.active.registered_at)],
                      ['Last used', data.active.last_used_at ? formatRelative(data.active.last_used_at) : 'Not yet'],
                      ['Passkey type', data.active.backed_up ? 'Synced passkey' : 'Device-bound'],
                    ].map(([label, value]) => (
                      <div key={label}>
                        <Typography variant="caption" className="text-base-content/70">
                          {label}
                        </Typography>
                        <Typography variant="body2" className="font-medium">
                          {value}
                        </Typography>
                      </div>
                    ))}
                  </div>
                  <Alert variant="success" className="mt-3">
                    Only this device can mark your attendance.
                  </Alert>
                </CardBody>
              </Card>
            ) : (
              <Alert variant="warning">Your device was revoked. Ask a {termLc('professor')} or admin to open a registration window, or request a device change below.</Alert>
            )}

            {!data.can_register && (
              <Card bordered className="shadow-sm">
                <CardBody>
                  <CardTitle>Changing phones?</CardTitle>
                  <Typography variant="body2" className="text-base-content/70">
                    Pick the professor or admin who should review it. Your current device keeps working until approved.
                  </Typography>
                  {data.pending_request ? (
                    <Alert variant="info" icon={getIconComponent('Clock', 20)}>
                      Request pending with {data.pending_request.reviewer?.name ?? 'a reviewer'} — sent{' '}
                      {formatRelative(data.pending_request.created_at)}: “{data.pending_request.reason}”
                    </Alert>
                  ) : (
                    <ChangeRequestForm />
                  )}
                </CardBody>
              </Card>
            )}
          </div>

          <Card bordered className="shadow-sm lg:col-span-2">
            <CardBody>
              <CardTitle>{getIconComponent('History', 20)} Device history</CardTitle>
              <DeviceHistoryTimeline history={data.history} devicesUsed={data.devices_used} />
            </CardBody>
          </Card>
        </div>
      )}
    </div>
  );
}
