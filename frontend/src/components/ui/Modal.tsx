import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { HiXMark } from 'react-icons/hi2';

import { Button, type ButtonVariant } from '@/components/ui/Button';
import { Form, FormField } from '@/components/ui/Form';
import { IconButton } from '@/components/ui/IconButton';
import { Textarea } from '@/components/ui/Input';
import { Heading, Text } from '@/components/ui/Typography';
import { cn } from '@/utils/cn';

const WIDTHS = { sm: 'max-w-md', md: 'max-w-lg', lg: 'max-w-2xl' } as const;

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  description?: ReactNode;
  footer?: ReactNode;
  size?: keyof typeof WIDTHS;
  children?: ReactNode;
}

const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';

export function Modal({ open, onClose, title, description, footer, size = 'md', children }: ModalProps) {
  const titleId = useId();
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    panel?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      if (e.key !== 'Tab' || !panel) return;
      const nodes = [...panel.querySelectorAll<HTMLElement>(FOCUSABLE)];
      const first = nodes[0];
      const last = nodes.at(-1);
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    const { overflow } = document.body.style;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      previouslyFocused?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-4">
      <div aria-hidden className="absolute inset-0 animate-fade-in bg-overlay backdrop-blur-[2px]" onClick={onClose} />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={cn(
          'relative w-full animate-slide-up rounded-t-panel border border-border bg-surface shadow-floating sm:rounded-panel',
          WIDTHS[size],
        )}
      >
        <div className="flex items-start justify-between gap-4 p-5 pb-0 sm:p-6 sm:pb-0">
          <div>
            <Heading id={titleId} level={2} size="md">
              {title}
            </Heading>
            {description && (
              <Text tone="muted" className="mt-1">
                {description}
              </Text>
            )}
          </div>
          <IconButton icon={HiXMark} label="Close" size="sm" onClick={onClose} />
        </div>
        <div className="max-h-[70vh] overflow-y-auto p-5 scrollbar-thin sm:p-6">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-border p-4 safe-bottom sm:px-6">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

interface ConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  onConfirm: (reason: string) => void | Promise<void>;
  title: string;
  description?: ReactNode;
  confirmLabel?: string;
  variant?: ButtonVariant;
  loading?: boolean;
  /** Ask for a free-text reason (e.g. revocation). */
  reason?: { label: string; required?: boolean; minLength?: number; placeholder?: string };
}

export function ConfirmDialog(props: ConfirmDialogProps) {
  // Mount the stateful body only while open, so every opening starts with a clean form.
  return props.open ? <ConfirmDialogBody {...props} /> : null;
}

function ConfirmDialogBody({
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = 'Confirm',
  variant = 'primary',
  loading,
  reason,
}: ConfirmDialogProps) {
  const [text, setText] = useState('');
  const [touched, setTouched] = useState(false);
  const min = reason?.required ? (reason.minLength ?? 3) : 0;
  const invalid = Boolean(reason) && text.trim().length < min;

  const submit = () => {
    setTouched(true);
    if (!invalid) void onConfirm(text.trim());
  };

  return (
    <Modal
      open
      onClose={onClose}
      title={title}
      description={description}
      size="sm"
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button variant={variant} loading={loading} onClick={submit}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      {reason ? (
        <Form onSubmit={submit}>
          <FormField
            label={reason.label}
            required={reason.required}
            error={touched && invalid ? `Please enter at least ${min} characters.` : null}
          >
            <Textarea value={text} placeholder={reason.placeholder} onChange={(e) => setText(e.target.value)} />
          </FormField>
        </Form>
      ) : (
        <Text tone="muted">This action is recorded in the audit log.</Text>
      )}
    </Modal>
  );
}
