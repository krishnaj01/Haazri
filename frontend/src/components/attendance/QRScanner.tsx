import { Scanner, type IDetectedBarcode } from '@yudiel/react-qr-scanner';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { LuZoomIn, LuZoomOut } from 'react-icons/lu';

import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { Range } from '@/components/ui/Range';
import { getIconComponent } from '@/utils';

interface QRScannerProps {
  /** Called once per new code with the decode time (client clock, ms). */
  onScan: (value: string, scannedAt: number) => void;
  paused?: boolean;
}

// Rear camera at a high resolution: a projector QR seen from the back of a room is small, and more
// pixels on it is what lets the decoder read it. Module-level so the Scanner never restarts the camera.
const CONSTRAINTS: MediaTrackConstraints = {
  facingMode: 'environment',
  width: { ideal: 1920 },
  height: { ideal: 1080 },
};

interface ZoomRange {
  min: number;
  max: number;
  step: number;
}

// `zoom` is a camera capability/constraint in Chromium (Android) but not yet in TypeScript's DOM types.
type ZoomCapabilities = MediaTrackCapabilities & { zoom?: { min: number; max: number; step?: number } };
type ZoomSettings = MediaTrackSettings & { zoom?: number };

/** The live camera track once the Scanner has started it (it owns the stream; we only adjust zoom). */
function useCameraTrack(container: React.RefObject<HTMLDivElement | null>, active: boolean): MediaStreamTrack | null {
  const [track, setTrack] = useState<MediaStreamTrack | null>(null);
  useEffect(() => {
    if (!active) return undefined;
    const find = () => {
      const video = container.current?.querySelector('video');
      const stream = video?.srcObject instanceof MediaStream ? video.srcObject : null;
      const live = stream?.getVideoTracks().find((t) => t.readyState === 'live') ?? null;
      setTrack((prev) => (prev === live ? prev : live));
    };
    find();
    // The camera starts asynchronously and can be restarted (permission prompt, tab switch).
    const timer = window.setInterval(find, 700);
    return () => window.clearInterval(timer);
  }, [container, active]);
  return track;
}

/** Hardware zoom of the camera track, when the browser exposes it (Chrome on Android does; iOS doesn't yet). */
function useZoom(track: MediaStreamTrack | null) {
  const range = useMemo<ZoomRange | null>(() => {
    const caps = (track?.getCapabilities?.() ?? {}) as ZoomCapabilities;
    if (!track || !caps.zoom || caps.zoom.max <= caps.zoom.min) return null;
    return { min: caps.zoom.min, max: caps.zoom.max, step: caps.zoom.step && caps.zoom.step > 0 ? caps.zoom.step : 0.1 };
  }, [track]);
  // The value chosen for this track; a new track (camera restarted) starts from its own setting.
  const [picked, setPicked] = useState<{ track: MediaStreamTrack; zoom: number } | null>(null);
  const value =
    picked && picked.track === track ? picked.zoom : ((track?.getSettings() as ZoomSettings | undefined)?.zoom ?? range?.min ?? 1);
  const pending = useRef<number | null>(null);
  const frame = useRef<number | null>(null);

  const apply = useCallback(
    (next: number) => {
      if (!track || !range) return;
      const clamped = Math.min(range.max, Math.max(range.min, Math.round(next / range.step) * range.step));
      setPicked({ track, zoom: clamped });
      // Slider drags and pinches fire fast; send at most one constraint change per frame.
      pending.current = clamped;
      if (frame.current != null) return;
      frame.current = window.requestAnimationFrame(() => {
        frame.current = null;
        const zoom = pending.current;
        if (zoom == null) return;
        track.applyConstraints({ advanced: [{ zoom } as MediaTrackConstraintSet] }).catch(() => {
          /* some phones refuse zoom while the torch is on; the slider just stays where it was */
        });
      });
    },
    [track, range],
  );

  useEffect(() => () => {
    if (frame.current != null) window.cancelAnimationFrame(frame.current);
  }, []);

  return { range, value, apply };
}

/** Rear-camera QR reader with zoom (slider, buttons, pinch). Records `scannedAt` at the exact moment of decoding. */
export const QRScanner: React.FC<QRScannerProps> = ({ onScan, paused }) => {
  const lastValue = useRef<string | null>(null);
  const container = useRef<HTMLDivElement>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const track = useCameraTrack(container, !paused && !cameraError);
  const { range, value, apply } = useZoom(track);
  const pinch = useRef<{ distance: number; zoom: number } | null>(null);

  const handle = useCallback(
    (codes: IDetectedBarcode[]) => {
      const scannedAt = Date.now();
      const code = codes[0]?.rawValue;
      if (!code || code === lastValue.current) return;
      lastValue.current = code;
      onScan(code, scannedAt);
    },
    [onScan],
  );

  const spread = (touches: React.TouchList) =>
    Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);

  if (cameraError) {
    return (
      <Alert variant="warning" icon={getIconComponent('AlertTriangle', 20)}>
        {cameraError} Allow camera access for this site, or open the QR link with your phone&apos;s camera app.
      </Alert>
    );
  }

  const step = range ? Math.max(range.step, (range.max - range.min) / 8) : 1;
  return (
    <div>
      <div
        ref={container}
        className="relative touch-none overflow-hidden rounded-box border border-base-300 bg-black shadow-xl"
        onTouchStart={(e) => {
          if (range && e.touches.length === 2) pinch.current = { distance: spread(e.touches), zoom: value };
        }}
        onTouchMove={(e) => {
          if (pinch.current && e.touches.length === 2) apply(pinch.current.zoom * (spread(e.touches) / pinch.current.distance));
        }}
        onTouchEnd={() => {
          pinch.current = null;
        }}
      >
        <Scanner
          onScan={handle}
          paused={paused}
          formats={['qr_code']}
          constraints={CONSTRAINTS}
          scanDelay={250}
          components={{ finder: true, torch: true }}
          styles={{ container: { aspectRatio: '1 / 1' } }}
          onError={(error) => setCameraError(error instanceof Error ? error.message : 'Could not start the camera.')}
        />
        {range && value > range.min && (
          <span className="pointer-events-none absolute top-3 left-3 rounded-full bg-black/60 px-2 py-0.5 text-xs font-semibold text-white">
            {value.toFixed(1)}×
          </span>
        )}
      </div>

      {range && (
        <div className="mt-3 flex items-center gap-2" aria-label="Camera zoom">
          <Button
            size="sm"
            variant="ghost"
            square
            aria-label="Zoom out"
            icon={<LuZoomOut size={18} />}
            disabled={value <= range.min}
            onClick={() => apply(value - step)}
          />
          <Range
            className="flex-1"
            size="sm"
            min={range.min}
            max={range.max}
            step={range.step}
            value={value}
            aria-label="Zoom"
            onChange={(e) => apply(Number(e.target.value))}
          />
          <Button
            size="sm"
            variant="ghost"
            square
            aria-label="Zoom in"
            icon={<LuZoomIn size={18} />}
            disabled={value >= range.max}
            onClick={() => apply(value + step)}
          />
        </div>
      )}
      {range && (
        <p className="mt-1 text-center text-xs text-base-content/70">Far from the screen? Zoom in (or pinch) until the code fills the frame.</p>
      )}
    </div>
  );
};
