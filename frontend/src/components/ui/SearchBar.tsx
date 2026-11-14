import React, { useEffect, useRef } from 'react';
import { getIconComponent } from '@/utils/utilityFunction';

interface SearchBarProps {
  autoFocus?: boolean;
  onBlur?: () => void;
  value?: string;
  onChange?: (e: React.ChangeEvent<HTMLInputElement>) => void;
  /** Shows a clear (×) button while there is text. */
  onClear?: () => void;
  placeholder?: string;
  width?: string;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  autoFocus,
  onBlur,
  value = '',
  onChange,
  onClear,
  placeholder = 'Search…',
  width = 'w-64',
}) => {
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (autoFocus) inputRef.current?.focus();
  }, [autoFocus]);

  return (
    <label className={`input input-sm flex items-center gap-2 ${width}`}>
      {getIconComponent('Search', 16, 'shrink-0 text-base-content/65')}
      <input
        ref={inputRef}
        type="text"
        role="searchbox"
        value={value}
        onChange={onChange}
        onBlur={onBlur}
        onKeyDown={(e) => e.key === 'Escape' && value && onClear?.()}
        placeholder={placeholder}
        aria-label={placeholder}
        className="min-w-0 grow"
      />
      {value && onClear && (
        <button
          type="button"
          aria-label="Clear search"
          className="btn btn-ghost btn-circle btn-xs shrink-0"
          onClick={() => {
            onClear();
            inputRef.current?.focus();
          }}
        >
          {getIconComponent('X', 14)}
        </button>
      )}
    </label>
  );
};
