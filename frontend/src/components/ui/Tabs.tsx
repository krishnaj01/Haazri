import { cn } from '@/utils/cn';

export interface TabItem<V extends string> {
  value: V;
  label: string;
  count?: number;
}

interface TabsProps<V extends string> {
  items: readonly TabItem<V>[];
  value: V;
  onChange: (value: V) => void;
  label: string;
  className?: string;
}

/** Segmented control (role=tablist). */
export function Tabs<V extends string>({ items, value, onChange, label, className }: TabsProps<V>) {
  return (
    <div role="tablist" aria-label={label} className={cn('inline-flex gap-1 rounded-control bg-surface-muted p-1', className)}>
      {items.map((item) => {
        const active = item.value === value;
        return (
          <button
            key={item.value}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(item.value)}
            className={cn(
              'inline-flex cursor-pointer items-center gap-2 rounded-sm px-3 py-1.5 text-sm font-medium transition-colors',
              active ? 'bg-surface text-fg shadow-subtle' : 'text-fg-muted hover:text-fg',
            )}
          >
            {item.label}
            {item.count !== undefined && (
              <span className={cn('rounded-pill px-1.5 text-2xs tabular', active ? 'bg-primary-soft text-primary-soft-fg' : 'bg-surface text-fg-subtle')}>
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
