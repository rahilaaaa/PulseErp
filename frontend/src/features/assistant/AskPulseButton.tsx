import { useLocation } from "react-router-dom";
import { ASSISTANT_PATH, CHAT_ICON, useAssistant } from "./useAssistant";
import "./assistant.css";

export default function AskPulseButton() {
  const { available, open, show, hide } = useAssistant();
  const { pathname } = useLocation();
  // The Ask Pulse page already shows the conversation.
  if (!available || pathname === ASSISTANT_PATH) return null;
  return <button type="button" className="assistant-trigger" aria-expanded={open} onClick={open ? hide : show}>
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round"><path d={CHAT_ICON} /></svg>
    <span>Ask Pulse</span>
  </button>;
}
