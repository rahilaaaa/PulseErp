import { NavLink } from "react-router-dom";
import { NavIcon } from "../../app/layouts/WorkspaceShell";
import { ASSISTANT_PATH, CHAT_ICON, useAssistant } from "./useAssistant";

/** The sidebar tab. It is shown wherever the server says the assistant is available. */
export default function AskPulseLink() {
  const { available } = useAssistant();
  if (!available) return null;
  return <NavLink aria-label="Ask Pulse" to={ASSISTANT_PATH}><NavIcon name="assistant" path={CHAT_ICON} /><span>Ask Pulse</span></NavLink>;
}
