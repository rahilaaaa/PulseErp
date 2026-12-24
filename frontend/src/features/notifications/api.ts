import api from "../../shared/api/axios";

import type {
  AppNotification,
  NotificationPage,
  NotificationPreference,
  NotificationScope,
} from "./types";

// Company feeds use the company in the access token. The platform feed is
// selected explicitly and only works for Platform Admins.
function scopeParams(scope: NotificationScope) {
  return scope === "platform" ? { scope: "platform" } : {};
}

export interface NotificationFilters {
  unread?: boolean;
  module?: string;
  cursor?: string | null;
  pageSize?: number;
}

export const getNotifications = async (
  scope: NotificationScope,
  filters: NotificationFilters = {},
): Promise<NotificationPage> => {
  const response = await api.get<NotificationPage>("/notifications/", {
    params: {
      ...scopeParams(scope),
      unread: filters.unread ? "true" : undefined,
      module: filters.module || undefined,
      cursor: filters.cursor || undefined,
      page_size: filters.pageSize,
    },
  });
  return response.data;
};

export const getUnreadCount = async (
  scope: NotificationScope,
): Promise<number> => {
  const response = await api.get<{ count: number }>(
    "/notifications/unread-count/",
    { params: scopeParams(scope) },
  );
  return response.data.count;
};

export const markNotificationRead = async (
  scope: NotificationScope,
  id: number,
  read = true,
): Promise<AppNotification> => {
  const response = await api.post<AppNotification>(
    `/notifications/${id}/${read ? "read" : "unread"}/`,
    {},
    { params: scopeParams(scope) },
  );
  return response.data;
};

export const markAllNotificationsRead = async (
  scope: NotificationScope,
  upToId?: number,
): Promise<number> => {
  const response = await api.post<{ updated: number }>(
    "/notifications/read-all/",
    upToId === undefined ? {} : { up_to_id: upToId },
    { params: scopeParams(scope) },
  );
  return response.data.updated;
};

export const getNotificationPreferences = async (
  scope: NotificationScope,
): Promise<NotificationPreference[]> => {
  const response = await api.get<NotificationPreference[]>(
    "/notifications/preferences/",
    { params: scopeParams(scope) },
  );
  return response.data;
};

export const updateNotificationPreferences = async (
  scope: NotificationScope,
  items: Pick<NotificationPreference, "event_type" | "in_app" | "email">[],
): Promise<NotificationPreference[]> => {
  const response = await api.put<NotificationPreference[]>(
    "/notifications/preferences/",
    items,
    { params: scopeParams(scope) },
  );
  return response.data;
};

export const getWebSocketTicket = async (
  scope: NotificationScope,
): Promise<string> => {
  const response = await api.post<{ ticket: string }>(
    "/notifications/ws-ticket/",
    {},
    { params: scopeParams(scope) },
  );
  return response.data.ticket;
};

// ws(s)://host/ws/notifications/, derived from the API base URL unless
// VITE_WS_BASE_URL is set.
export function notificationSocketUrl(ticket: string): string {
  const configured = import.meta.env.VITE_WS_BASE_URL as string | undefined;
  const apiBase =
    (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
    "http://127.0.0.1:8000/api";
  const base =
    configured ||
    new URL(apiBase, window.location.origin).origin.replace(/^http/, "ws");
  return `${base.replace(/\/$/, "")}/ws/notifications/?ticket=${encodeURIComponent(ticket)}`;
}
