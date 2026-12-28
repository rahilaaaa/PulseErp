import { createContext, useContext } from "react";
import type { Choice, Question, Turn } from "./types";

export const ASSISTANT_PATH = "/assistant";
export const CHAT_ICON = "M4 4h16v12H9l-5 4zM8 9h8M8 12h5";

export interface Entry { id: number; question: string; turn: Turn }

export interface Assistant {
  /** The server has said whether the assistant is available. */
  ready: boolean;
  available: boolean;
  open: boolean;
  suggestions: Choice[];
  entries: Entry[];
  /** The question being answered now. */
  pending: string | null;
  error: string;
  canRetry: boolean;
  show: () => void;
  hide: () => void;
  ask: (label: string, question: Question) => void;
  retry: () => void;
  stop: () => void;
  restart: () => void;
}

export const AssistantContext = createContext<Assistant | null>(null);

export function useAssistant() {
  const value = useContext(AssistantContext);
  if (!value) throw new Error("useAssistant must be used inside AssistantProvider");
  return value;
}
