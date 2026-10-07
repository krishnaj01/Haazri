import { useNow } from '@/hooks/useNow';

/**
 * Seconds (fractional) until `targetMs`, corrected by `offsetMs` (server − client clock),
 * plus progress (1 → 0) relative to `totalMs`.
 */
export function useCountdown(targetMs: number | null | undefined, { offsetMs = 0, totalMs, tickMs = 250 } = {} as {
  offsetMs?: number;
  totalMs?: number;
  tickMs?: number;
}) {
  const now = useNow(tickMs, targetMs != null);
  if (targetMs == null) return { seconds: 0, progress: 0, expired: true };
  const remainingMs = Math.max(0, targetMs - (now + offsetMs));
  return {
    seconds: remainingMs / 1000,
    progress: totalMs ? Math.min(1, remainingMs / totalMs) : 0,
    expired: remainingMs === 0,
  };
}
