import { useAssistant } from "./useAssistant";
import "./assistant.css";

export default function AskPulseButton() {
  const { available, open, show, hide } = useAssistant();
  if (!available) return null;
  return <button type="button" className="assistant-trigger" aria-expanded={open} onClick={open ? hide : show}>
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round"><path d="M4 4h16v12H9l-5 4zM8 9h8M8 12h5" /></svg>
    <span>Ask Pulse</span>
  </button>;
}
