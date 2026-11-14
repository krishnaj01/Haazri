import React from 'react';
import { LuScanLine } from 'react-icons/lu';

import { env } from '@/config/env';

interface BrandLogoProps {
  size?: number;
  className?: string;
}

/** Brand mark (the template's glowing-logo treatment, with a scan icon). */
export const BrandLogo: React.FC<BrandLogoProps> = ({ size = 120, className = '' }) => (
  <span className={`relative inline-flex ${className}`}>
    <LuScanLine aria-hidden size={size} className="absolute inset-0 text-primary opacity-30 blur-2xl" />
    <LuScanLine aria-hidden size={size} className="relative text-primary drop-shadow-2xl" />
  </span>
);

interface WordmarkProps {
  /** Mark size in px; the name scales with it. */
  size?: number;
  /** Show "IIT Bhilai" under the name. */
  tagline?: boolean;
  className?: string;
}

/** Mark + "Haazri" in the brand face (solid primary), optional small-caps "IIT Bhilai". */
export const Wordmark: React.FC<WordmarkProps> = ({ size = 32, tagline = true, className = '' }) => (
  <span className={`inline-flex min-w-0 items-center gap-2 ${className}`} aria-label={env.shortName}>
    <BrandLogo size={size} />
    <span className="min-w-0 leading-none">
      <span className="font-brand block font-extrabold tracking-tight text-primary" style={{ fontSize: size * 0.85, lineHeight: 1 }}>
        {env.shortName}
      </span>
      {tagline && (
        <span
          className="mt-1 block truncate font-semibold tracking-[0.18em] text-base-content/50 uppercase"
          style={{ fontSize: Math.max(9, size * 0.3) }}
        >
          IIT Bhilai
        </span>
      )}
    </span>
  </span>
);
