/** Runtime configuration (same-origin defaults: nginx serves the SPA and /api/v1). */
export const env = {
  apiBase: import.meta.env.VITE_API_URL ?? '/api/v1',
  appName: 'IIT Bhilai Attendance',
  shortName: 'Attendance',
  collegeDomain: 'iitbhilai.ac.in',
} as const;

export function wsUrl(path: string): string {
  const { protocol, host } = window.location;
  return `${protocol === 'https:' ? 'wss' : 'ws'}://${host}${env.apiBase}${path}`;
}

export const POLL = { pendingApprovalMs: 15_000, liveSessionsMs: 20_000, qrFallbackMs: 5_000 } as const;
export const PAGE_SIZE = 20;
