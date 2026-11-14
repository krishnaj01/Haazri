import React, { type JSX } from 'react';

import type { typographyClasses as TypographyClassMap } from '@/themes/typography';

type Variant = keyof typeof TypographyClassMap;

interface TypographyProps {
  variant: Variant;
  children: React.ReactNode;
  className?: string;
  component?: keyof JSX.IntrinsicElements;
}

const DEFAULT_ELEMENT: Record<Variant, keyof JSX.IntrinsicElements> = {
  h1: 'h1',
  h2: 'h2',
  h3: 'h3',
  h4: 'h4',
  h5: 'h5',
  h6: 'h6',
  body1: 'p',
  body2: 'p',
  caption: 'p',
  div: 'div',
  span: 'span',
};

/** Text with the app's type scale (the `.typography-custom-*` classes in index.css). */
export const Typography: React.FC<TypographyProps> = ({ variant, children, className = '', component }) =>
  React.createElement(component ?? DEFAULT_ELEMENT[variant], { className: `typography-custom-${variant} ${className}` }, children);
