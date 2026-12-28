import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import ModalFrame from "../../shared/components/ModalFrame";
import CardView from "./Cards";
import type { Turn } from "./types";
import { useAssistant } from "./useAssistant";
import "./assistant.css";

const narrow = window.matchMedia("(width < 768px)");
function subscribe(notify: () => void) {
  narrow.addEventListener("change", notify);
  return () => narrow.removeEventListener("change", notify);
}

function caption({ scope, as_of, timezone }: Turn) {
  const time = new Date(as_of).toLocaleString("en-GB", { timeZone: timezone, day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  return `${scope} · ${time} · ${timezone}`;
}

export default function AssistantPanel() {
  const { hide } = useAssistant();
  const mobile = useSyncExternalStore(subscribe, () => narrow.matches);

  // Focus returns to whatever opened the panel. Read while rendering: the input takes focus before effects here run.
  const [opener] = useState(() => document.activeElement as HTMLElement | null);
  useEffect(() => () => { if (opener?.isConnected) opener.focus(); }, [opener]);

  if (mobile) return <ModalFrame labelledBy="assistant-title" onClose={hide} dismissOutside={false} className="assistant-dialog">
    <Conversation onOpen={hide} onClose={hide} />
  </ModalFrame>;
  return <aside className="assistant-panel" aria-labelledby="assistant-title"
    onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); hide(); } }}>
    <Conversation onClose={hide} />
  </aside>;
}

interface ConversationProps {
  /** Called when a link is followed. */
  onOpen?: () => void;
  /** Without it there is no Close button, as on the Ask Pulse page. */
  onClose?: () => void;
}

export function Conversation({ onOpen = () => {}, onClose }: ConversationProps) {
  const { available, suggestions, entries, pending, error, canRetry, ask, retry, stop, restart } = useAssistant();
  const [draft, setDraft] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => input.current?.focus(), []);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [entries, pending, error]);

  function submit() {
    const text = draft.trim();
    if (!text || pending) return;
    setDraft("");
    ask(text, { text });
  }

  return <>
    <header className="assistant-header">
      {onClose ? <h2 id="assistant-title">Ask Pulse</h2> : <h1 id="assistant-title">Ask Pulse</h1>}
      {entries.length > 0 && <button type="button" className="erp-button" onClick={() => { restart(); input.current?.focus(); }}>New chat</button>}
      {onClose && <button type="button" className="assistant-close" aria-label="Close assistant" onClick={onClose}>
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><path d="M5 5l14 14M5 19 19 5" /></svg>
      </button>}
    </header>
    <div className="assistant-body" role="log" aria-live="polite" aria-label="Conversation">
      {entries.length === 0 && !pending && <div className="assistant-start">
        <p>Ask about your work, or how to do something in Pulse.</p>
        {suggestions.map((item) => <button type="button" key={item.label} onClick={() => ask(item.label, { choice: item.choice })}>{item.label}</button>)}
      </div>}
      {entries.map(({ id, question, turn }, index) => <article key={id}>
        <p className="assistant-question"><span className="assistant-hidden">You asked: </span>{question}</p>
        <p className="assistant-answer">{turn.message}</p>
        {turn.scope && <p className="assistant-scope">{caption(turn)}</p>}
        {turn.cards.map((card, position) => <CardView key={position} card={card} onOpen={onOpen} />)}
        {turn.choices.length > 0 && <div className="assistant-choices">{turn.choices.map((item) =>
          <button type="button" key={item.choice} disabled={index < entries.length - 1 || pending !== null}
            onClick={() => ask(item.label, { choice: item.choice })}>{item.label}</button>)}</div>}
      </article>)}
      {pending && <article>
        <p className="assistant-question">{pending}</p>
        <p className="assistant-scope" role="status">Checking…</p>
      </article>}
      {error && <div className="assistant-error" role="alert"><p>{error}</p>
        {canRetry && <button type="button" className="erp-button" onClick={retry}>Try again</button>}</div>}
      <div ref={end} />
    </div>
    <form className="assistant-form" onSubmit={(event) => { event.preventDefault(); submit(); }}>
      <textarea ref={input} rows={2} maxLength={500} value={draft} disabled={!available} aria-label="Your question"
        aria-describedby="assistant-hint" placeholder="Ask a question…" onChange={(event) => setDraft(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            submit();
          }
        }} />
      {pending ? <button type="button" className="erp-button" onClick={stop}>Stop</button> : <button type="submit" className="erp-button erp-primary" disabled={!draft.trim()}>Send</button>}
      <small id="assistant-hint">Names and numbers are hidden before AI is used. Please don’t include medical or private details.</small>
    </form>
  </>;
}
