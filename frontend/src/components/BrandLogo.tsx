import React from 'react';
import { LuCheck, LuScan } from 'react-icons/lu';

import { env } from '@/config/env';
import { institution } from '@/config/institution';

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

/**
 * The name as drawn: Devanagari "हा" + the Latin "Z" with a nukta dot (for ज़) + "री", one colour.
 * In Baloo 2 the Z's cap height already meets the Devanagari headline; weight 700 matches the
 * Devanagari stroke thickness at 800. A small gap keeps the Z aligned, not joined.
 */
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
    <span aria-hidden className="relative inline-block" style={{ fontWeight: 700, lineHeight: 1, margin: '0 0.07em' }}>
      Z
      <span className="absolute left-1/2 rounded-full bg-current" style={{ top: '0.81em', width: '0.13em', height: '0.13em', transform: 'translateX(-50%)' }} />
    </span>
    <span aria-hidden lang="hi">री</span>
  </span>
);

interface WordmarkProps {
  /** Mark size in px; the name scales with it. */
  size?: number;
  /** Show the institution's short name under the name. */
  tagline?: boolean;
  className?: string;
}

/** Square mark + the drawn name; with a tagline, name + tagline are about the mark's height, centred on it. */
export const Wordmark: React.FC<WordmarkProps> = ({ size = 32, tagline = true, className = '' }) => (
  <span className={`inline-flex min-w-0 items-center gap-2.5 ${className}`}>
    <BrandLogo size={size} />
    {tagline ? (
      <span className="flex min-w-0 flex-col" style={{ gap: size * 0.04 }}>
        {/* Line box tall enough for the nukta dot, so the tagline never runs into it. */}
        <BrandName fontSize={size * 0.74} lineHeight={1.12} />
        <span className="block truncate leading-none font-semibold tracking-[0.16em] text-base-content/65 uppercase" style={{ fontSize: Math.max(10, size * 0.27) }}>
          {institution().short_name}
        </span>
      </span>
    ) : (
      <BrandName fontSize={size * 0.85} lineHeight={1} />
    )}
  </span>
);
