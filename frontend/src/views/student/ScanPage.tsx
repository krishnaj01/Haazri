import { useCallback, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

import { PageHeader, VerificationStatus } from '@/components/attendance';
import { QRScanner } from '@/components/attendance/QRScanner';
import { Typography } from '@/components/Typography';
import { Alert } from '@/components/ui/Alert';
import { LinkButton } from '@/components/ui/Button';
import { Card, CardBody } from '@/components/ui/Card';
import { useAuthStore, useScanStore } from '@/store';
import { getIconComponent } from '@/utils';

export default function ScanPage() {
  const user = useAuthStore((s) => s.user);
  const [params, setParams] = useSearchParams();
  const { step, phase, outcome, error, record, submit, start, reset } = useScanStore();
  const urlToken = params.get('t');

  useEffect(() => {
    // Opened via the phone's native camera (QR encodes /scan?t=…): the scan happened just now.
    const openedAt = Date.now();
    if (urlToken && user?.has_active_device) {
      void submit(urlToken, openedAt);
      setParams({}, { replace: true });
    } else {
      start();
    }
    return reset;
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const onScan = useCallback((value: string, scannedAt: number) => void submit(value, scannedAt), [submit]);
  const scanning = step === 'scanning' || step === 'idle';

  if (!user?.has_active_device) {
    return (
      <div className="p-4 sm:p-6">
        <PageHeader title="Scan QR" />
        <Alert variant="warning" icon={getIconComponent('Smartphone', 20)}>
          <span className="flex flex-wrap items-center justify-between gap-3">
            You need to register this phone before you can mark attendance.
            <LinkButton to="/student/device" size="sm">Register this phone</LinkButton>
          </span>
        </Alert>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md p-4 sm:p-6">
      <PageHeader title="Scan QR" description="Point your camera at the code on the projector." />
      {scanning ? (
        <>
          <QRScanner onScan={onScan} />
          <Typography variant="caption" className="mt-4 flex items-center justify-center gap-1.5 text-base-content/60">
            {getIconComponent('Fingerprint', 14)} You&apos;ll confirm with your fingerprint, face or PIN.
          </Typography>
        </>
      ) : (
        <Card bordered>
          <CardBody>
            <VerificationStatus step={step} phase={phase} outcome={outcome} error={error} confirmedAt={record?.confirmed_at} onRetry={start} />
          </CardBody>
        </Card>
      )}
    </div>
  );
}
