import { QRCodeSVG } from 'qrcode.react';
import React from 'react';

import { Typography } from '@/components/Typography';
import { Badge } from '@/components/ui/Badge';
import { RadialProgress } from '@/components/ui/RadialProgress';
import { useCountdown } from '@/hooks/useCountdown';
import type { QRCode } from '@/types';

interface DynamicQRProps {
  qr: QRCode | null;
  clockOffsetMs: number;
}

/**
 * The projector QR. It encodes *this* app's /scan deep link so a phone's native camera opens
 * the same UI. White quiet zone in every theme so all cameras read it.
 */
export const DynamicQR: React.FC<DynamicQRProps> = ({ qr, clockOffsetMs }) => {
  const { seconds, progress } = useCountdown(qr?.expires_at, {
    offsetMs: clockOffsetMs,
    totalMs: (qr?.rotation_seconds ?? 6) * 1000,
  });
  const url = qr ? `${window.location.origin}/scan?t=${encodeURIComponent(qr.token)}` : '';

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="rounded-3xl bg-white p-5 text-black shadow-2xl sm:p-7">
        {qr ? (
          <QRCodeSVG value={url} level="M" marginSize={0} bgColor="transparent" fgColor="currentColor" className="size-[min(70vw,60vh,28rem)]" title="Attendance QR code" />
        ) : (
          <div className="skeleton size-[min(70vw,60vh,28rem)]" />
        )}
      </div>
      {qr && (
        <div className="flex items-center gap-4">
          <RadialProgress value={progress * 100} size="md" variant={seconds < 2 ? 'warning' : 'primary'} thickness="5px" showValue={false}>
            <span className="tabular font-semibold">{Math.ceil(seconds)}</span>
          </RadialProgress>
          <div>
            <Badge variant={qr.phase === 'START' ? 'success' : 'warning'} className="gap-1">
              <span className="status status-xs animate-pulse bg-current" />
              {qr.phase === 'START' ? 'Check-in QR' : 'Final verification QR'}
            </Badge>
            <Typography variant="body2" className="mt-1 text-base-content/70">
              New code every {qr.rotation_seconds}s — screenshots expire.
            </Typography>
          </div>
        </div>
      )}
    </div>
  );
};
