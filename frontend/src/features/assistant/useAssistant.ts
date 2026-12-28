import { createContext, useContext } from "react";
import type { Choice, Question, Turn } from "./types";

export interface Entry { id: number; question: string; turn: Turn }

export interface Assistant {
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
