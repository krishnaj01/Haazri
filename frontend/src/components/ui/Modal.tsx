import React, { useEffect } from 'react';

interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  children: React.ReactNode;
  className?: string;
  backdrop?: boolean;
  responsive?: boolean;
}

interface ModalBoxProps {
  children: React.ReactNode;
  className?: string;
}

interface ModalActionProps {
  children: React.ReactNode;
  className?: string;
}

export const Modal: React.FC<ModalProps> = ({
  isOpen,
  onClose,
  children,
  className = '',
  backdrop = true,
  responsive = false,
}) => {
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  const classes = [
    'modal',
    isOpen && 'modal-open',
    responsive && 'modal-bottom sm:modal-middle',
    className
  ].filter(Boolean).join(' ');

  return (
    <div className={classes} role="dialog" aria-modal={isOpen || undefined}>
      <div className="modal-box relative max-h-[90vh]">
        <button
          type="button"
          aria-label="Close"
          className="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
          onClick={onClose}
        >
          ✕
        </button>
        {children}
      </div>
      {backdrop && (
        <div className="modal-backdrop" onClick={onClose}>
          <button>close</button>
        </div>
      )}
    </div>
  );
};

export const ModalBox: React.FC<ModalBoxProps> = ({ children, className = '' }) => (
  <div className={`modal-box ${className}`}>{children}</div>
);

export const ModalAction: React.FC<ModalActionProps> = ({ children, className = '' }) => (
  <div className={`modal-action ${className}`}>{children}</div>
);