const dateTime = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' });
const dateOnly = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium' });
const timeOnly = new Intl.DateTimeFormat('en-IN', { timeStyle: 'short' });
const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

type DateInput = string | number | Date | null | undefined;

const toDate = (value: DateInput): Date | null => (value == null ? null : new Date(value));

const formatterFor =
  (formatter: Intl.DateTimeFormat) =>
  (value: DateInput, fallback = '—'): string => {
    const date = toDate(value);
    return date ? formatter.format(date) : fallback;
  };

export const formatDateTime = formatterFor(dateTime);
export const formatDate = formatterFor(dateOnly);
export const formatTime = formatterFor(timeOnly);

export function formatRelative(v: DateInput, now = Date.now()): string {
  const date = toDate(v);
  if (!date) return '—';
  const seconds = Math.round((date.getTime() - now) / 1000);
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ['day', 86_400],
    ['hour', 3_600],
    ['minute', 60],
  ];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) return relative.format(Math.round(seconds / size), unit);
  }
  return relative.format(seconds, 'second');
}

export function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.ceil(totalSeconds));
  const m = Math.floor(s / 60);
  return m ? `${m}:${String(s % 60).padStart(2, '0')}` : `${s}s`;
}

export const formatPercent = (value: number) => `${Number.isInteger(value) ? value : value.toFixed(1)}%`;

export const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('');

export const titleCase = (value: string) =>
  value.toLowerCase().replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
