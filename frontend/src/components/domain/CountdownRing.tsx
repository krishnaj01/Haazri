import { cn } from '@/utils/cn';

const SIZES = { sm: 'size-12 text-sm', md: 'size-16 text-base', lg: 'size-24 text-2xl' } as const;
const TONES = { primary: 'var(--color-primary)', warning: 'var(--color-warning)', danger: 'var(--color-danger)' } as const;

interface CountdownRingProps {
  /** 1 → 0 as time runs out. */
  progress: number;
  label: string;
  size?: keyof typeof SIZES;
  tone?: keyof typeof TONES;
  className?: string;
}

/** Circular countdown drawn with a conic-gradient (no SVG). */
export function CountdownRing({ progress, label, size = 'md', tone = 'primary', className }: CountdownRingProps) {
  const deg = Math.max(0, Math.min(1, progress)) * 360;
  return (
    <div
      role="timer"
      aria-label={label}
      className={cn('relative grid shrink-0 place-items-center rounded-pill', SIZES[size], className)}
      style={{ background: `conic-gradient(${TONES[tone]} ${deg}deg, var(--color-surface-muted) 0deg)` }}
    >
      <span className="absolute inset-[6px] rounded-pill bg-surface" />
      <span className="relative font-semibold text-fg tabular">{label}</span>
    </div>
  );
}
