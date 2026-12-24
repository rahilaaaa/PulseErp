import { useLayoutEffect, useRef, type ReactNode } from "react";

interface ModalFrameProps {
  labelledBy: string;
  describedBy?: string;
  onClose: () => void;
  alert?: boolean;
  busy?: boolean;
  dismissOutside?: boolean;
  className?: string;
  children: ReactNode;
}

export default function ModalFrame({
  labelledBy, describedBy, onClose, alert, busy, dismissOutside = true, className = "", children,
}: ModalFrameProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog ref={ref} className={`erp-form-dialog ${className}`}
      role={alert ? "alertdialog" : undefined}
      aria-labelledby={labelledBy} aria-describedby={describedBy} aria-busy={busy}
      onCancel={event => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      onMouseDown={event => {
        if (busy || !dismissOutside || event.target !== event.currentTarget) return;
        const { left, top, right, bottom } = event.currentTarget.getBoundingClientRect();
        if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) onClose();
      }}>
      {children}
    </dialog>
  );
}
