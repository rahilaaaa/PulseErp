import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { isAxiosError } from "axios";
import { useLocation } from "react-router-dom";
import { usePermissions } from "../authorization/usePermissions";
import { getCapabilities, sendMessage } from "./api";
import AssistantPanel from "./AssistantPanel";
import { failureText } from "./targets";
import type { Capabilities, Question } from "./types";
import { ASSISTANT_PATH, AssistantContext, type Assistant, type Entry } from "./useAssistant";

const OFF: Capabilities = { enabled: false };
const MAX_ENTRIES = 20;

/** One conversation. Mount it once per user and company; it starts again when access changes. */
export function AssistantProvider({ children }: { children: ReactNode }) {
  const { permissions, loading } = usePermissions();
  const access = loading ? null : permissions.join();
  const [loaded, setLoaded] = useState<{ access: string; capabilities: Capabilities } | null>(null);
  const [open, setOpen] = useState(false);
  const onPage = useLocation().pathname === ASSISTANT_PATH;
  const [entries, setEntries] = useState<Entry[]>([]);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [failed, setFailed] = useState<{ label: string; question: Question } | null>(null);
  const [round, setRound] = useState(0);
  const context = useRef("");
  const request = useRef<AbortController | null>(null);
  const sequence = useRef(0);

  // Answers belong to the access they were given under, so they go when it changes.
  const [shownFor, setShownFor] = useState(access);
  if (shownFor !== access) {
    setShownFor(access);
    setEntries([]);
    setPending(null);
    setError("");
    setFailed(null);
  }

  useEffect(() => {
    if (access === null) return;
    const controller = new AbortController();
    getCapabilities(controller.signal)
      .then((capabilities) => {
        if (controller.signal.aborted) return;
        context.current = capabilities.enabled ? capabilities.context : "";
        setLoaded({ access, capabilities });
      })
      .catch(() => { if (!controller.signal.aborted) setLoaded({ access, capabilities: OFF }); });
    return () => {
      controller.abort();
      request.current?.abort();
      request.current = null;
    };
  }, [access, round]);

  const ready = loaded !== null && loaded.access === access;
  const capabilities = ready ? loaded.capabilities : OFF;

  const stop = useCallback(() => {
    request.current?.abort();
    request.current = null;
    setPending(null);
  }, []);

  const restart = useCallback(() => {
    stop();
    setEntries([]);
    setError("");
    setFailed(null);
    setRound((value) => value + 1);
  }, [stop]);

  const ask = useCallback((label: string, question: Question) => {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setPending(label);
    setError("");
    setFailed(null);
    const finish = () => {
      request.current = null;
      setPending(null);
    };
    sendMessage(context.current, question, controller.signal).then((turn) => {
      if (controller.signal.aborted) return;
      finish();
      context.current = turn.context;
      const entry = { id: ++sequence.current, question: label, turn };
      setEntries((previous) => turn.reset ? [entry] : [...previous, entry].slice(-MAX_ENTRIES));
    }).catch((failure: unknown) => {
      if (controller.signal.aborted) return;
      finish();
      const status = isAxiosError(failure) ? failure.response?.status : undefined;
      if (status === 403 || status === 409) {
        setEntries([]);
        setRound((value) => value + 1);
      } else {
        setFailed({ label, question });
      }
      setError(failureText(status));
    });
  }, []);

  const value = useMemo<Assistant>(() => ({
    ready, available: capabilities.enabled, open, entries, pending, error, canRetry: failed !== null,
    suggestions: capabilities.enabled ? capabilities.suggestions : [],
    show: () => setOpen(true), hide: () => setOpen(false),
    ask, stop, restart, retry: () => { if (failed) ask(failed.label, failed.question); },
  }), [ready, capabilities, open, entries, pending, error, failed, ask, stop, restart]);

  return <AssistantContext.Provider value={value}>
    {children}
    {open && !onPage && (capabilities.enabled || error) && <AssistantPanel />}
  </AssistantContext.Provider>;
}
