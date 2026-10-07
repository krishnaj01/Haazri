import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { IconType } from 'react-icons';

import { cn } from '@/utils/cn';

export interface MenuItem {
  label: string;
  icon?: IconType;
  onSelect: () => void;
  tone?: 'default' | 'danger';
}

interface MenuProps {
  trigger: (props: { open: boolean; toggle: () => void }) => ReactNode;
  items: MenuItem[];
  header?: ReactNode;
  align?: 'left' | 'right';
}

/** Lightweight dropdown menu (click outside / Escape to close). */
export function Menu({ trigger, items, header, align = 'right' }: MenuProps) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative">
      {trigger({ open, toggle: () => setOpen((o) => !o) })}
      {open && (
        <div
          role="menu"
          className={cn(
            'absolute z-40 mt-2 min-w-56 animate-fade-in rounded-card border border-border bg-surface p-1.5 shadow-floating',
            align === 'right' ? 'right-0' : 'left-0',
          )}
        >
          {header && <div className="border-b border-border px-3 pt-1.5 pb-2.5">{header}</div>}
          {items.map(({ label, icon: Icon, onSelect, tone }) => (
            <button
              key={label}
              role="menuitem"
              type="button"
              onClick={() => {
                setOpen(false);
                onSelect();
              }}
              className={cn(
                'flex w-full cursor-pointer items-center gap-2.5 rounded-sm px-3 py-2 text-left text-sm transition-colors hover:bg-surface-hover',
                tone === 'danger' ? 'text-danger' : 'text-fg',
              )}
            >
              {Icon && <Icon aria-hidden className="size-4" />}
              {label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
