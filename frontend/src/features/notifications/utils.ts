import type { NotificationScope } from "./types";

export const MODULE_LABELS: Record<string, string> = {
  core: "Workspace",
  hrms: "HRMS",
  project_management: "Project Management",
  billing: "Billing",
  platform: "Platform",
};

export function historyPath(scope: NotificationScope): string {
  return scope === "platform"
    ? "/platform-admin/notifications"
    : "/notifications";
}

export function preferencesPath(scope: NotificationScope): string {
  return scope === "platform"
    ? "/platform-admin/notifications/settings"
    : "/settings/notifications";
}

export function timeAgo(iso: string): string {
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "Just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString();
}
