import { env } from '@/config/env';
import { DEFAULT_INSTITUTION } from '@/config/institutionDefaults';
import type { PublicConfig } from '@/types';

/**
 * Tunables owned by the backend (backend/config/haazri.yaml), served at GET /api/v1/config.
 * Loaded once before the first render (main.tsx); these defaults only apply if that fails.
 * The values are module-level `let`s so existing imports (`ATTENDANCE_THRESHOLD`, …) read
 * the loaded value through ES live bindings.
 */
export const DEFAULT_CONFIG: PublicConfig = {
  institution: DEFAULT_INSTITUTION,
  attendance_threshold: 75,
  at_risk_min_lectures: 3,
  streak_alert: 3,
  qr_rotation_seconds: 6,
  check_in_window_seconds: 600,
  final_window_seconds: 300,
  min_final_window_seconds: 30,
  max_final_window_seconds: 1800,
  report_timezone: 'Asia/Kolkata',
};

export let appConfig: PublicConfig = DEFAULT_CONFIG;
export let ATTENDANCE_THRESHOLD = DEFAULT_CONFIG.attendance_threshold;
export let STREAK_ALERT = DEFAULT_CONFIG.streak_alert;

function apply(config: PublicConfig): void {
  appConfig = config;
  ATTENDANCE_THRESHOLD = config.attendance_threshold;
  STREAK_ALERT = config.streak_alert;
}

/** Fetch the public config (no auth); keep the defaults if it's slow or unavailable. */
export async function loadRuntimeConfig(timeoutMs = 2500): Promise<void> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(`${env.apiBase}/config`, { signal: controller.signal, credentials: 'omit' });
    if (resp.ok) {
      const loaded = (await resp.json()) as Partial<PublicConfig>;
      const inst = { ...DEFAULT_INSTITUTION, ...loaded.institution };
      apply({
        ...DEFAULT_CONFIG,
        ...loaded,
        institution: { ...inst, terms: { ...DEFAULT_INSTITUTION.terms, ...inst.terms } },
      });
    }
  } catch {
    /* offline or slow: defaults */
  } finally {
    window.clearTimeout(timer);
  }
}
