import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import type { IconType } from 'react-icons';
import { HiChevronDown } from 'react-icons/hi2';

import { cn } from '@/utils/cn';

export const fieldStyles = (invalid?: boolean) =>
  cn(
    'w-full rounded-control border bg-surface text-sm text-fg placeholder:text-fg-subtle',
    'transition-[border-color,box-shadow] duration-150 outline-none',
    'focus:border-primary focus:shadow-glow disabled:cursor-not-allowed disabled:bg-surface-muted disabled:opacity-70',
    invalid ? 'border-danger' : 'border-border hover:border-border-strong',
  );

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  icon?: IconType;
  invalid?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { icon: Icon, invalid, className, ...rest },
  ref,
) {
  return (
    <div className="relative">
      {Icon && <Icon aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-fg-subtle" />}
      <input
        ref={ref}
        aria-invalid={invalid || undefined}
        className={cn(fieldStyles(invalid), 'h-10 px-3', Icon && 'pl-9', className)}
        {...rest}
      />
    </div>
  );
});

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  invalid?: boolean;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { invalid, className, rows = 3, ...rest },
  ref,
) {
  return (
    <textarea
      ref={ref}
      rows={rows}
      aria-invalid={invalid || undefined}
      className={cn(fieldStyles(invalid), 'resize-y px-3 py-2', className)}
      {...rest}
    />
  );
});

export interface SelectOption<V extends string = string> {
  value: V;
  label: string;
}

interface SelectProps<V extends string> extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'onChange'> {
  options: readonly SelectOption<V>[];
  placeholder?: string;
  invalid?: boolean;
  onValueChange?: (value: V) => void;
}

export function Select<V extends string = string>({
  options,
  placeholder,
  invalid,
  className,
  onValueChange,
  ...rest
}: SelectProps<V>) {
  return (
    <div className="relative">
      <select
        aria-invalid={invalid || undefined}
        onChange={(e) => onValueChange?.(e.target.value as V)}
        className={cn(fieldStyles(invalid), 'h-10 cursor-pointer appearance-none pr-9 pl-3', className)}
        {...rest}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <HiChevronDown aria-hidden className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-fg-subtle" />
    </div>
  );
}
