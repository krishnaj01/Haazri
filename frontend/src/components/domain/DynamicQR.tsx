import { QRCodeSVG } from 'qrcode.react';

import { CountdownRing } from '@/components/domain/CountdownRing';
import { Badge, Skeleton, Text } from '@/components/ui';
import { useCountdown } from '@/hooks/useCountdown';
import type { QRCode } from '@/types/api';
import { cn } from '@/utils/cn';

interface DynamicQRProps {
  qr: QRCode | null;
  clockOffsetMs: number;
  className?: string;
}

/** The projector QR. White quiet-zone in both themes so every phone camera reads it. */
export function DynamicQR({ qr, clockOffsetMs, className }: DynamicQRProps) {
  const { seconds, progress } = useCountdown(qr?.expires_at, {
    offsetMs: clockOffsetMs,
    totalMs: (qr?.rotation_seconds ?? 6) * 1000,
  });

  return (
    <div className={cn('flex flex-col items-center gap-6', className)}>
      <div className="rounded-panel bg-white p-5 text-black shadow-floating sm:p-7">
        {qr ? (
          <QRCodeSVG
            value={qr.url}
            level="M"
            marginSize={0}
            bgColor="transparent"
            fgColor="currentColor"
            className="size-[min(70vw,60vh,28rem)]"
            title="Attendance QR code"
          />
        ) : (
          <Skeleton className="size-[min(70vw,60vh,28rem)] bg-black/5" />
        )}
      </div>
      {qr && (
        <div className="flex items-center gap-4">
          <CountdownRing progress={progress} label={`${Math.ceil(seconds)}`} tone={seconds < 2 ? 'warning' : 'primary'} />
          <div>
            <Badge tone={qr.phase === 'START' ? 'success' : 'warning'} dot="pulse">
              {qr.phase === 'START' ? 'Check-in QR' : 'Final verification QR'}
            </Badge>
            <Text tone="muted" className="mt-1">
              New code every {qr.rotation_seconds}s — screenshots expire.
            </Text>
          </div>
        </div>
      )}
    </div>
  );
}
