import React from 'react';
import { Link } from 'react-router-dom';

interface BreadcrumbItem {
  label: string;
  href?: string;
  current?: boolean;
}

interface BreadcrumbsProps {
  items: BreadcrumbItem[];
  className?: string;
}

/** Single-line trail; earlier crumbs link back up. Truncates instead of scrolling. */
export const Breadcrumbs: React.FC<BreadcrumbsProps> = ({ items, className = '' }) => (
  <nav aria-label="Breadcrumb" className={`min-w-0 text-sm ${className}`}>
    <ol className="flex min-w-0 items-center gap-1.5 whitespace-nowrap">
      {items.map((item, index) => (
        <li key={item.href ?? index} className="flex min-w-0 items-center gap-1.5">
          {index > 0 && <span aria-hidden className="text-base-content/40">/</span>}
          {item.current || !item.href ? (
            <span aria-current={item.current ? 'page' : undefined} className="truncate font-semibold text-base-content">
              {item.label}
            </span>
          ) : (
            <Link to={item.href} className="truncate text-base-content/70 hover:text-primary">
              {item.label}
            </Link>
          )}
        </li>
      ))}
    </ol>
  </nav>
);
