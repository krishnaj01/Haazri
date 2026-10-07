import { useCallback, useEffect } from 'react';
import { HiOutlineDevicePhoneMobile, HiOutlineFingerPrint } from 'react-icons/hi2';
import { useSearchParams } from 'react-router';

import { QRScanner } from '@/components/domain/QRScanner';
import { VerificationStatus } from '@/components/domain/VerificationStatus';
import { PageHeader } from '@/components/layout/PageHeader';
import { Callout, Card, LinkButton, Text } from '@/components/ui';
import { useScanFlow } from '@/features/attendance/useScanFlow';
import { useAuth } from '@/features/auth/useAuth';

export default function ScanPage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const { flow, submit, start, reset } = useScanFlow();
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
    return () => {
      reset();
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const onScan = useCallback((value: string, scannedAt: number) => void submit(value, scannedAt), [submit]);
  const scanning = flow.step === 'scanning' || flow.step === 'idle';

  if (!user?.has_active_device) {
    return (
      <>
        <PageHeader title="Scan QR" />
        <Callout
          tone="warning"
          icon={HiOutlineDevicePhoneMobile}
          title="No registered device"
          action={<LinkButton to="/student/device" size="sm">Register this phone</LinkButton>}
        >
          You need to register this phone before you can mark attendance.
        </Callout>
      </>
    );
  }

  return (
    <div className="mx-auto max-w-md">
      <PageHeader title="Scan QR" description="Point your camera at the code on the projector." />
      {scanning ? (
        <>
          <QRScanner onScan={onScan} />
          <Text tone="muted" size="xs" className="mt-4 flex items-center justify-center gap-1.5 text-center">
            <HiOutlineFingerPrint aria-hidden className="size-4" /> You&apos;ll confirm with your fingerprint, face or PIN.
          </Text>
        </>
      ) : (
        <Card>
          <VerificationStatus
            step={flow.step}
            phase={flow.phase}
            outcome={flow.outcome}
            error={flow.error}
            confirmedAt={flow.record?.confirmed_at}
            onRetry={start}
          />
        </Card>
      )}
    </div>
  );
}
