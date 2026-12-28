import { useState } from "react";
import type { Question } from "./types";
import { useAssistant } from "./useAssistant";
import "./assistant.css";

/** The Dashboard prompt box. The conversation itself continues in the side panel. */
export default function DashboardAssistant() {
  const { available, suggestions, pending, show, ask } = useAssistant();
  const [draft, setDraft] = useState("");
  if (!available) return null;

  function send(label: string, question: Question) {
    show();
    ask(label, question);
  }

  return <section className="assistant-prompt" aria-label="Ask Pulse">
    <form onSubmit={(event) => {
      event.preventDefault();
      const text = draft.trim();
      if (!text || pending) return;
      setDraft("");
      send(text, { text });
    }}>
      <input aria-label="Ask Pulse a question" maxLength={500} value={draft} placeholder="Ask Pulse about your work…"
        onChange={(event) => setDraft(event.target.value)} />
      <button type="submit" className="erp-button erp-primary" disabled={!draft.trim() || pending !== null}>Ask</button>
    </form>
    {suggestions.length > 0 && <div className="assistant-chips">{suggestions.slice(0, 4).map((item) =>
      <button type="button" key={item.label} disabled={pending !== null} onClick={() => send(item.label, { choice: item.choice })}>{item.label}</button>)}</div>}
  </section>;
}
