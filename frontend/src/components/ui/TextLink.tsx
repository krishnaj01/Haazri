import type { AnchorHTMLAttributes } from 'react';
import { Link, type LinkProps } from 'react-router';

import { cn } from '@/utils/cn';

const STYLE = 'font-medium text-primary underline-offset-4 hover:underline';

export function TextLink({ className, ...rest }: LinkProps) {
  return <Link className={cn(STYLE, className)} {...rest} />;
}

/** For links leaving the SPA (e.g. the OAuth redirect or a file download). */
export function ExternalLink({ className, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement>) {
  return <a className={cn(STYLE, className)} {...rest} />;
}
