import { env } from '@/config/env';

/** Download an authenticated file (e.g. CSV export) without exposing the token in a URL. */
export async function downloadFile(path: string, token: string | null, fallbackName: string): Promise<void> {
  const response = await fetch(`${env.apiBase}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: 'include',
  });
  if (!response.ok) throw new Error(`Download failed (${response.status})`);
  const disposition = response.headers.get('content-disposition') ?? '';
  const name = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(await response.blob());
  const link = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
