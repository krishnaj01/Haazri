import React from 'react';
import { LuCheck, LuScan } from 'react-icons/lu';

import { env } from '@/config/env';

interface BrandLogoProps {
  size?: number;
  className?: string;
}

const CORNER_STROKE = 2.6;
const TICK_SCALE = 0.5;

/** Brand mark: scanner corners with a tick inside, flat, one colour (primary). Same as public/favicon.svg. */
export const BrandLogo: React.FC<BrandLogoProps> = ({ size = 120, className = 'text-primary' }) => (
  <span aria-hidden className={`relative inline-flex shrink-0 items-center justify-center ${className}`} style={{ width: size, height: size }}>
    <LuScan size={size} strokeWidth={CORNER_STROKE} className="absolute inset-0" />
    {/* Scaled down, so a proportionally thicker stroke keeps the tick as heavy as the corners. */}
    <LuCheck size={size * TICK_SCALE} strokeWidth={CORNER_STROKE / TICK_SCALE} className="relative" />
  </span>
);

// The drawn Z, in 1/1000 em, measured against Baloo 2 ExtraBold: its top bar sits on the Devanagari
// headline (0.615em above the baseline) at the headline's thickness, the diagonal matches the stems,
// and a nukta dot hangs below (Z̤ stands in for ज़). Rounded joins echo the font's soft corners.
const Z = { W: 450, H: 615, T: 118, D: 185, BELOW: 230, DOT: 60, ROUND: 26 };
const Z_POINTS = [
  [0, 0], [Z.W, 0], [Z.W, Z.T], [Z.D, Z.H - Z.T], [Z.W, Z.H - Z.T],
  [Z.W, Z.H], [0, Z.H], [0, Z.H - Z.T], [Z.W - Z.D, Z.T], [0, Z.T],
].map((p) => p.join(',')).join(' ');

/** The name as drawn: Devanagari "हा" + a Latin Z with a nukta + "री", in one colour and weight. */
export const BrandName: React.FC<{ fontSize: number; className?: string; lineHeight?: number }> = ({
  fontSize,
  className = 'text-primary',
  lineHeight = 1.25,
}) => (
  <span
    role="img"
    aria-label={env.shortName}
    className={`font-brand inline-block font-extrabold whitespace-nowrap ${className}`}
    style={{ fontSize, lineHeight }}
  >
    <span aria-hidden lang="hi">हा</span>
    <svg
      aria-hidden
      viewBox={`${-Z.ROUND / 2} 0 ${Z.W + Z.ROUND} ${Z.H + Z.BELOW}`}
      fill="currentColor"
      stroke="currentColor"
      strokeWidth={Z.ROUND}
      strokeLinejoin="round"
      style={{
        display: 'inline',
        overflow: 'visible',
        width: `${(Z.W + Z.ROUND) / 1000}em`,
        height: `${(Z.H + Z.BELOW) / 1000}em`,
        verticalAlign: `-${Z.BELOW / 1000}em`,
        margin: '0 0.07em', // a clear gap: aligned with the headline, not joined to it
      }}
    >
      <polygon points={Z_POINTS} transform={`translate(0 ${Z.ROUND / 2}) scale(1 ${(Z.H - Z.ROUND) / Z.H})`} />
      <circle cx={Z.W / 2} cy={Z.H + 40 + Z.DOT} r={Z.DOT} stroke="none" />
    </svg>
    <span aria-hidden lang="hi">री</span>
  </span>
);

interface WordmarkProps {
  /** Mark size in px; the name scales with it. */
  size?: number;
  /** Show "IIT Bhilai" under the name. */
  tagline?: boolean;
  className?: string;
}

/** Square mark + the drawn name; with a tagline the text column is exactly as tall as the mark. */
export const Wordmark: React.FC<WordmarkProps> = ({ size = 32, tagline = true, className = '' }) => (
  <span className={`inline-flex min-w-0 items-center gap-2 ${className}`}>
    <BrandLogo size={size} />
    {tagline ? (
      <span className="flex min-w-0 flex-col justify-between" style={{ height: size }}>
        <BrandName fontSize={size * 0.66} lineHeight={0.95} />
        <span className="block truncate leading-none font-semibold tracking-[0.18em] text-base-content/50 uppercase" style={{ fontSize: Math.max(8, size * 0.24) }}>
          IIT Bhilai
        </span>
      </span>
    ) : (
      <BrandName fontSize={size * 0.8} lineHeight={1} />
    )}
  </span>
);
