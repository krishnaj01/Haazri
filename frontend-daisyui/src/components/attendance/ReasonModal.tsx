import React, { useState } from 'react';

import { Typography } from '@/components/Typography';
import { Button } from '@/components/ui/Button';
import { Textarea } from '@/components/ui/Textarea';
import { BaseModal } from '@/features/modals/components/BaseModal';

interface ReasonModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (reason: string) => Promise<void> | void;
  title: string;
  message?: React.ReactNode;
  confirmText?: string;
  variant?: 'primary' | 'error' | 'warning' | 'success';
  loading?: boolean;
  /** Ask for a free-text reason; required reasons need ≥ minLength characters. */
  reason?: { label: string; required?: boolean; minLength?: number; placeholder?: string };
}

/** The template's ConfirmModal with an optional reason field (audit-logged actions). */
export const ReasonModal: React.FC<ReasonModalProps> = (props) => (props.isOpen ? <ReasonModalBody {...props} /> : null);

const ReasonModalBody: React.FC<ReasonModalProps> = ({
  onClose,
  onConfirm,
  title,
  message,
  confirmText = 'Confirm',
  variant = 'primary',
  loading,
  reason,
}) => {
  const [text, setText] = useState('');
  const [touched, setTouched] = useState(false);
  const min = reason?.required ? (reason.minLength ?? 3) : 0;
  const invalid = Boolean(reason) && text.trim().length < min;

  const submit = () => {
    setTouched(true);
    if (!invalid) void onConfirm(text.trim());
  };

  return (
    <BaseModal isOpen onClose={onClose} title={title}>
      <div className="space-y-4">
        {message && (
          <Typography variant="body2" className="text-base-content/80" component="div">
            {message}
          </Typography>
        )}
        {reason && (
          <Textarea
            label={reason.label}
            placeholder={reason.placeholder}
            value={text}
            maxLength={500}
            onChange={(e) => setText(e.target.value)}
            error={touched && invalid ? `Please enter at least ${min} characters.` : undefined}
          />
        )}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button variant={variant} loading={loading} onClick={submit}>
            {confirmText}
          </Button>
        </div>
      </div>
    </BaseModal>
  );
};
