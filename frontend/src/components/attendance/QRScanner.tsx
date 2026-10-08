import { Scanner, type IDetectedBarcode } from '@yudiel/react-qr-scanner';
import React, { useCallback, useRef, useState } from 'react';

import { Alert } from '@/components/ui/Alert';
import { getIconComponent } from '@/utils';

interface QRScannerProps {
  /** Called once per new code with the decode time (client clock, ms). */
  onScan: (value: string, scannedAt: number) => void;
  paused?: boolean;
}

/** Rear-camera QR reader. Records `scannedAt` at the exact moment of decoding. */
export const QRScanner: React.FC<QRScannerProps> = ({ onScan, paused }) => {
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
      <Alert variant="warning" icon={getIconComponent('AlertTriangle', 20)}>
        {cameraError} Allow camera access for this site, or open the QR link with your phone&apos;s camera app.
      </Alert>
    );
  }
  return (
    <div className="overflow-hidden rounded-box border border-base-300 bg-black shadow-xl">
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
};
