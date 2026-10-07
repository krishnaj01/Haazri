/** Runtime configuration (Vite env with same-origin defaults). */
export const env = {
  apiBase: import.meta.env.VITE_API_BASE ?? '/api/v1',
  appName: 'IIT Bhilai Attendance',
  collegeDomain: 'iitbhilai.ac.in',
} as const;

export function wsUrl(path: string): string {
  const { protocol, host } = window.location;
  return `${protocol === 'https:' ? 'wss' : 'ws'}://${host}${env.apiBase}${path}`;
}
