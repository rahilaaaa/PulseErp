import { Conversation } from "./AssistantPanel";
import { useAssistant } from "./useAssistant";
import "./assistant.css";

export default function AssistantPage() {
  const { ready, available, error } = useAssistant();
  if (!ready) return <div className="page-loading"><div className="spinner" /><p>Loading Ask Pulse…</p></div>;
  if (!available && !error) return <div className="page-loading"><h1>Ask Pulse</h1><p>Ask Pulse isn’t available in this workspace right now.</p></div>;
  return <section className="assistant-page-view" aria-labelledby="assistant-title"><Conversation /></section>;
}
