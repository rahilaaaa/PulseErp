import { NotificationContext } from "./useNotifications";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import {
  getNotifications,
  getUnreadCount,
  getWebSocketTicket,
  markAllNotificationsRead,
  markNotificationRead,
  notificationSocketUrl,
} from "./api";

import type {
  AppNotification,
  NotificationScope,
} from "./types";

// Polling only runs while the WebSocket is down.
const POLL_INTERVAL_MS = 30_000;
const LATEST_LIMIT = 10;
const MAX_RETRY_DELAY_MS = 30_000;
const PING_INTERVAL_MS = 25_000;

type ServerMessage =
  | { type: "notification.created"; notification: AppNotification }
  | { type: "feed.changed" }
  | { type: "permissions.changed" }
  | { type: "pong" };

/**
 * One feed: the active company's, or the Platform Admin feed.
 * Mount it with key={companyId} so switching company starts a fresh feed.
 */
export function NotificationProvider({
  scope,
  children,
}: {
  scope: NotificationScope;
  children: ReactNode;
}) {
  const [unreadCount, setUnreadCount] = useState(0);
  const [latest, setLatest] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(true);
  const [version, setVersion] = useState(0);
  const [live, setLive] = useState(false);
  const newestId = useRef<number | null>(null);

  const pendingRefresh = useRef<Promise<void> | null>(null);
  const refresh = useCallback((isCurrent: () => boolean = () => true) =>
    pendingRefresh.current ?? (pendingRefresh.current = Promise.all([getUnreadCount(scope), getNotifications(scope, { pageSize: LATEST_LIMIT })])
      .then(([count, page]) => {
        if (!isCurrent()) return;
        setUnreadCount(count);
        setLatest(page.results);
        const topId = page.results[0]?.id ?? null;
        if (newestId.current !== null && topId !== newestId.current) {
          setVersion((value) => value + 1);
        }
        newestId.current = topId;
      })
      .catch((error: unknown) => { console.error("Failed to load notifications:", error); })
      .finally(() => { pendingRefresh.current = null; if (isCurrent()) setLoading(false); })), [scope]);

  const handleMessage = useCallback((message: ServerMessage) => {
    switch (message.type) {
      case "notification.created": {
        const item = message.notification;
        setLatest((items) =>
          [item, ...items.filter((existing) => existing.id !== item.id)].slice(0, LATEST_LIMIT),
        );
        if (!item.is_read) setUnreadCount((count) => count + 1);
        newestId.current = Math.max(newestId.current ?? 0, item.id);
        setVersion((value) => value + 1);
        break;
      }
      case "feed.changed":
        void refresh();
        setVersion((value) => value + 1);
        break;
      case "permissions.changed":
        window.dispatchEvent(new Event("pulse:permissions-changed"));
        break;
    }
  }, [refresh]);

  // Live connection with automatic reconnection (exponential backoff).
  useEffect(() => {
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pingTimer: number | undefined;
    let attempt = 0;
    let stopped = false;
    const fallback = window.setTimeout(() => { if (!stopped) void refresh(); }, 2000);

    const scheduleRetry = () => {
      if (stopped) return;
      const delay = Math.min(MAX_RETRY_DELAY_MS, 1000 * 2 ** attempt) + Math.random() * 500;
      attempt += 1;
      retryTimer = window.setTimeout(() => void connect(), delay);
    };

    const connect = async () => {
      let ticket: string;
      try {
        ticket = await getWebSocketTicket(scope);
      } catch {
        if (!stopped) void refresh();
        scheduleRetry();
        return;
      }
      if (stopped) return;

      socket = new WebSocket(notificationSocketUrl(ticket));

      socket.onopen = () => {
        window.clearTimeout(fallback);
        attempt = 0;
        setLive(true);
        // Catch up on anything sent while disconnected.
        void refresh();
        pingTimer = window.setInterval(() => {
          socket?.send(JSON.stringify({ type: "ping" }));
        }, PING_INTERVAL_MS);
      };

      socket.onmessage = (event) => {
        try {
          handleMessage(JSON.parse(event.data) as ServerMessage);
        } catch (error) {
          console.error("Bad notification message:", error);
        }
      };

      socket.onclose = () => {
        window.clearInterval(pingTimer);
        socket = null;
        setLive(false);
        scheduleRetry();
      };
    };

    void connect();

    return () => {
      stopped = true;
      window.clearTimeout(fallback);
      window.clearTimeout(retryTimer);
      window.clearInterval(pingTimer);
      socket?.close();
    };
  }, [scope, refresh, handleMessage]);

  useEffect(() => {
    if (live) return;

    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void refresh();
      }
    }, POLL_INTERVAL_MS);

    const onFocus = () => void refresh();
    window.addEventListener("focus", onFocus);

    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [live, refresh]);

  // Unread count in the browser tab title.
  useEffect(() => {
    const base = document.title.replace(/^\(\d+\+?\) /, "");
    document.title = unreadCount > 0 ? `(${unreadCount > 99 ? "99+" : unreadCount}) ${base}` : base;
    return () => {
      document.title = document.title.replace(/^\(\d+\+?\) /, "");
    };
  }, [unreadCount]);

  const markRead = useCallback(
    async (notification: AppNotification, read = true) => {
      if (notification.is_read === read) return;
      const updated = await markNotificationRead(scope, notification.id, read);
      setLatest((items) =>
        items.map((item) => (item.id === updated.id ? updated : item)),
      );
      setUnreadCount((count) => Math.max(0, count + (read ? -1 : 1)));
      setVersion((value) => value + 1);
    },
    [scope],
  );

  const markAllRead = useCallback(async () => {
    // Only what the user has seen; anything newer stays unread.
    await markAllNotificationsRead(scope, newestId.current ?? undefined);
    await refresh();
    setVersion((value) => value + 1);
  }, [scope, refresh]);

  const value = useMemo(
    () => ({
      scope,
      unreadCount,
      latest,
      loading,
      live,
      version,
      refresh,
      markRead,
      markAllRead,
    }),
    [scope, unreadCount, latest, loading, live, version, refresh, markRead, markAllRead],
  );

  return (
    <NotificationContext.Provider value={value}>
      {children}
    </NotificationContext.Provider>
  );
}
