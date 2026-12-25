import { useCallback, useEffect, useState } from "react";
import api from "../../../shared/api/axios";
import { getApiErrorMessage } from "../api";
import type { Task, TaskComment, TaskCommentAttachment, TaskSubmission, TaskSubmissionAttachment, SubmissionReview } from "../types";

import type { Actions } from "./access";

export type { Actions, Section } from "./access";
export interface Version {
  id: number;
  version: number;
  status: string;
  submitter: string;
  reviewer: string;
  submitted_at: string | null;
  created_at: string;
  decision: SubmissionReview["decision"] | null;
  decided_at: string | null;
  excerpt: string;
  files?: number;
  links: number;
}
export interface Summary {
  task: Task;
  actions: Actions;
  revision: string;
  pending: number | null;
  aggregate_limit: number;
  latest?: Version | null;
  decision?: Version | null;
  recent?: Pick<TaskComment, "id" | "author_name" | "body" | "created_at">[];
}
export interface Detail extends TaskSubmission {
  submitter: string;
  reviewer: string;
  can_decide: boolean;
}
export interface EventRow {
  id: number;
  source: string;
  label: string;
  timestamp: string;
  actor: string;
  submission?: number;
  version?: number;
  fields?: [string, string | number | null, string | number | null][];
  note?: [string, string] | null;
  files?: (TaskSubmissionAttachment | TaskCommentAttachment)[];
  links?: string[];
}
export interface Result<T> {
  results: T[];
  count?: number;
  next: string | null;
  previous: string | null;
}

export const base = (id: string) => "/plugins/project-management/tasks/" + id + "/workspace/";
export const taskPath = (id: string) => "/projects/tasks/" + id;
export const dateTime = (value: string) => new Date(value).toLocaleString(undefined, {
  dateStyle: "medium", timeStyle: "medium",
});
export const day = (value: string | null) => value
  ? new Date(value + "T00:00:00").toLocaleDateString(undefined, { dateStyle: "medium" }) : "Not set";
export const decisionName = (value: string) => value === "approved" ? "Approved" : "Changes requested";
export const failure = (error: unknown) => getApiErrorMessage(error, "Could not complete this action. Check access and try again.");

export async function saveChanges(summary: Summary, changes: Record<string, unknown>) {
  return (await api.patch<Summary | undefined>(base(summary.task.id), { ...changes, revision: summary.revision })).data;
}

/**
 * GET with abort on change. A refresh of the same URL keeps showing the previous data until the
 * new response arrives; a failed read (including 403) clears it. A new URL never shows old data.
 */
export function useRead<T>(url: string, generation = 0) {
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState<{ url: string; data?: T; error?: string }>();
  const refresh = useCallback(() => setRetry(n => n + 1), []);
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    api.get<T>(url, { signal: controller.signal }).then(({ data }) => {
      if (!controller.signal.aborted) setResult({ url, data });
    }).catch(error => {
      if (!controller.signal.aborted) setResult({ url, error: failure(error) });
    });
    return () => controller.abort();
  }, [url, generation, retry]);
  const current = result?.url === url ? result : undefined;
  return { data: current?.data, error: current?.error, refresh };
}
