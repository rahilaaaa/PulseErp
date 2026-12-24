import { useId, type ReactNode } from "react";
import ModalFrame from "./ModalFrame";

export default function FormDialog({ title, onClose, children, busy, className }: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  busy?: boolean;
  className?: string;
}) {
  const titleId = useId();
  return (
    <ModalFrame labelledBy={titleId} onClose={onClose} busy={busy} className={className} dismissOutside={false}>
      <h2 id={titleId}>{title}</h2>
      {children}
    </ModalFrame>
  );
}
