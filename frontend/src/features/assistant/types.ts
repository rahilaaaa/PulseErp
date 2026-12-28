import type { AccessId } from "../../app/navigation/access";

export interface Target { type: string; id: string }
export interface Row { title: string; detail: string; badge?: string; target?: Target }
export type Card =
  | { kind: "list"; rows: Row[]; total: number; page?: AccessId | "" }
  | { kind: "stats"; items: { label: string; value: string }[]; page?: AccessId | "" }
  | { kind: "steps"; title: string; steps: string[]; page?: AccessId | "" }
  | { kind: "notice"; tone: "info" | "warning"; text: string };
export interface Choice { label: string; choice: string }
export interface Turn {
  message: string;
  scope: string;
  as_of: string;
  timezone: string;
  cards: Card[];
  choices: Choice[];
  context: string;
  /** Access changed: everything shown before this answer must be removed. */
  reset?: boolean;
}
export type Capabilities = { enabled: false } |
  { enabled: true; timezone: string; suggestions: Choice[]; context: string };
export type Question = { text: string } | { choice: string };
