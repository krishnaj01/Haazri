import React from 'react';
import { LuScanLine } from 'react-icons/lu';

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
