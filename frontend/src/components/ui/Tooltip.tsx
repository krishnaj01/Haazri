import React, { useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

type TooltipPosition = 'top' | 'bottom' | 'left' | 'right';

interface TooltipProps {
  children: React.ReactNode;
  tip: string;
  position?: TooltipPosition;
  className?: string;
  /** Render nothing extra (e.g. an expanded sidebar already shows the label). */
  disabled?: boolean;
}

const GAP = 8;

/**
 * Tooltip rendered in a portal with fixed positioning, so scroll containers (tables, the
 * sidebar) and stacking contexts can never clip or cover it.
 */
export const Tooltip: React.FC<TooltipProps> = ({ children, tip, position = 'bottom', className = '', disabled = false }) => {
  const anchor = useRef<HTMLDivElement>(null);
  const bubble = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [style, setStyle] = useState<React.CSSProperties>({ visibility: 'hidden' });
  const id = useId();

  useLayoutEffect(() => {
    if (!open || !anchor.current || !bubble.current) return;
    const a = anchor.current.getBoundingClientRect();
    const b = bubble.current.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    let side = position;
    // Flip when there is no room on the requested side.
    if (side === 'right' && a.right + GAP + b.width > vw) side = 'left';
    if (side === 'left' && a.left - GAP - b.width < 0) side = 'right';
    if (side === 'top' && a.top - GAP - b.height < 0) side = 'bottom';
    if (side === 'bottom' && a.bottom + GAP + b.height > vh) side = 'top';
    let top: number;
    let left: number;
    if (side === 'top' || side === 'bottom') {
      top = side === 'top' ? a.top - GAP - b.height : a.bottom + GAP;
      left = a.left + a.width / 2 - b.width / 2;
    } else {
      top = a.top + a.height / 2 - b.height / 2;
      left = side === 'left' ? a.left - GAP - b.width : a.right + GAP;
    }
    left = Math.min(Math.max(4, left), vw - b.width - 4);
    top = Math.min(Math.max(4, top), vh - b.height - 4);
    setStyle({ top, left, visibility: 'visible' });
  }, [open, position, tip]);

  useLayoutEffect(() => {
    if (!open) return;
    const close = () => setOpen(false);
    window.addEventListener('scroll', close, true);
    window.addEventListener('resize', close);
    return () => {
      window.removeEventListener('scroll', close, true);
      window.removeEventListener('resize', close);
    };
  }, [open]);

  if (disabled || !tip) return <div className={className}>{children}</div>;

  const show = () => {
    setStyle({ visibility: 'hidden' });
    setOpen(true);
  };
  const hide = () => setOpen(false);

  return (
    <div
      ref={anchor}
      className={className}
      aria-describedby={open ? id : undefined}
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
      onClick={hide}
    >
      {children}
      {open &&
        createPortal(
          <div
            ref={bubble}
            id={id}
            role="tooltip"
            style={style}
            className="pointer-events-none fixed z-[1000] max-w-xs rounded-md bg-neutral px-2 py-1 text-xs text-neutral-content shadow-lg"
          >
            {tip}
          </div>,
          document.body,
        )}
    </div>
  );
};
