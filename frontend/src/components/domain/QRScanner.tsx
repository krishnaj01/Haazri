import { Scanner, type IDetectedBarcode } from '@yudiel/react-qr-scanner';
import { useCallback, useRef, useState } from 'react';
import { HiOutlineVideoCameraSlash } from 'react-icons/hi2';

import { Callout } from '@/components/ui';

interface QRScannerProps {
  /** Called once per new code with the decode time (client clock, ms). */
  onScan: (value: string, scannedAt: number) => void;
  paused?: boolean;
}

/** Rear-camera QR reader. Records `scannedAt` at the exact moment of decoding. */
export function QRScanner({ onScan, paused }: QRScannerProps) {
  const lastValue = useRef<string | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);

  const handle = useCallback(
    (codes: IDetectedBarcode[]) => {
      const scannedAt = Date.now();
      const value = codes[0]?.rawValue;
      if (!value || value === lastValue.current) return;
      lastValue.current = value;
      onScan(value, scannedAt);
    },
    [onScan],
  );

  if (cameraError) {
    return (
      <Callout tone="warning" icon={HiOutlineVideoCameraSlash} title="Camera unavailable">
        {cameraError} Allow camera access for this site, or open the QR link with your phone&apos;s camera app.
      </Callout>
    );
  }

  return (
    <div className="overflow-hidden rounded-panel border border-border bg-black shadow-raised">
      <Scanner
        onScan={handle}
        paused={paused}
        formats={['qr_code']}
        constraints={{ facingMode: 'environment' }}
        scanDelay={250}
        components={{ finder: true, torch: true }}
        styles={{ container: { aspectRatio: '1 / 1' } }}
        onError={(error) => setCameraError(error instanceof Error ? error.message : 'Could not start the camera.')}
      />
    </div>
  );
}
