import { useEffect, useState } from 'react';

/**
 * Current time (ms), re-rendering every `intervalMs` while `active`.
 * A change of `resetKey` (e.g. a new deadline) refreshes the time right away instead of at the next tick.
 */
export function useNow(intervalMs = 1000, active = true, resetKey?: unknown): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const tick = () => setNow(Date.now());
    const first = window.setTimeout(tick, 0);
    const id = window.setInterval(tick, intervalMs);
    return () => {
      window.clearTimeout(first);
      window.clearInterval(id);
    };
  }, [intervalMs, active, resetKey]);
  return now;
}
