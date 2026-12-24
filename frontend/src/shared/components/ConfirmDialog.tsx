import { useId } from "react";
import ModalFrame from "./ModalFrame";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  loading?: boolean;
  loadingText?: string;
  onConfirm: () => void;
  onCancel: () => void;
}

export default function ConfirmDialog({
  open, title, message, confirmText = "Confirm", cancelText = "Cancel",
  loading = false, loadingText = "Please wait...", onConfirm, onCancel,
}: ConfirmDialogProps) {
  const titleId = useId();
  const messageId = useId();
  if (!open) return null;
  return (
    <ModalFrame alert labelledBy={titleId} describedBy={messageId} busy={loading} onClose={onCancel}>
      <h2 id={titleId}>{title}</h2>
      <p id={messageId}>{message}</p>
      <footer>
        <button type="button" className="erp-button" disabled={loading} onClick={onCancel}>{cancelText}</button>
        <button type="button" className="erp-button erp-danger" disabled={loading} onClick={onConfirm}>
          {loading ? loadingText : confirmText}
        </button>
      </footer>
    </ModalFrame>
  );
}
