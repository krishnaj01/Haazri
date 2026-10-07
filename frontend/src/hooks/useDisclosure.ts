import { useCallback, useState } from 'react';

/** open/close state for modals, with an optional payload (e.g. the row being acted on). */
export function useDisclosure<T = undefined>() {
  const [state, setState] = useState<{ open: boolean; payload: T | null }>({ open: false, payload: null });
  const open = useCallback((payload?: T) => setState({ open: true, payload: payload ?? null }), []);
  const close = useCallback(() => setState((s) => ({ ...s, open: false })), []);
  return { isOpen: state.open, payload: state.payload, open, close };
}
