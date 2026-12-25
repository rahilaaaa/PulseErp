import { createContext, useContext } from "react";
import type { AppNotification, NotificationScope } from "./types";

interface NotificationContextType {
  scope: NotificationScope;
  unreadCount: number;
  latest: AppNotification[];
  loading: boolean;
  // True while the live connection is open.
  live: boolean;
  // Increases whenever the feed changes, so pages can reload their lists.
  version: number;
  refresh: () => Promise<void>;
  markRead: (notification: AppNotification, read?: boolean) => Promise<void>;
  markAllRead: () => Promise<void>;
}

export const NotificationContext =
  createContext<NotificationContextType | undefined>(undefined);

export function useNotifications() {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error("useNotifications must be used inside NotificationProvider.");
  }
  return context;
}
