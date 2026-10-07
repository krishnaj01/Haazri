import { useEffect, useState } from 'react';
import { HiMagnifyingGlass } from 'react-icons/hi2';

import { Input } from '@/components/ui/Input';
import { useDebounce } from '@/hooks/useDebounce';

interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  label?: string;
  delayMs?: number;
  className?: string;
}

/** Debounced search box: types instantly, reports after a pause. */
export function SearchInput({ value, onChange, placeholder = 'Search…', label = 'Search', delayMs = 300, className }: SearchInputProps) {
  const [draft, setDraft] = useState(value);
  const [synced, setSynced] = useState(value);
  const debounced = useDebounce(draft, delayMs);

  if (value !== synced) {
    setSynced(value);
    setDraft(value);
  }
  useEffect(() => {
    if (debounced !== value) onChange(debounced);
  }, [debounced]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className={className}>
      <Input type="search" icon={HiMagnifyingGlass} aria-label={label} placeholder={placeholder} value={draft} onChange={(e) => setDraft(e.target.value)} />
    </div>
  );
}
