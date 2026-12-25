import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { getNotifications } from "../api";
import NotificationItem from "../components/NotificationItem";
import { useNotifications } from "../useNotifications";
import { MODULE_LABELS, preferencesPath } from "../utils";

import type { AppNotification } from "../types";

import "../components/Notifications.css";

export default function NotificationsPage() {
  const { scope, unreadCount, version, markAllRead } = useNotifications();

  const [unreadOnly, setUnreadOnly] = useState(false);
  const [module, setModule] = useState("");
  const [items, setItems] = useState<AppNotification[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState({ scope, unreadOnly, module, version });
  if (query.scope !== scope || query.unreadOnly !== unreadOnly || query.module !== module || query.version !== version) {
    setQuery({ scope, unreadOnly, module, version });
    setItems([]);
    setNextCursor(null);
    setLoading(true);
    setError(null);
  }

  const latestRequest = useRef(0);
  const load = useCallback((cursor: string | null) => {
    const request = ++latestRequest.current;
    const isCurrent = () => request === latestRequest.current;
    return getNotifications(query.scope, { unread: query.unreadOnly, module: query.module, cursor })
      .then((page) => {
        if (!isCurrent()) return;
        setItems((current) => (cursor ? [...current, ...page.results] : page.results));
        setNextCursor(page.next ? new URL(page.next).searchParams.get("cursor") : null);
        setError(null);
      })
      .catch(() => { if (isCurrent()) setError("Could not load notifications."); })
      .finally(() => { if (isCurrent()) setLoading(false); });
  }, [query]);

  useEffect(() => {
    void load(null);
    return () => { latestRequest.current += 1; };
  }, [load]);

  const modules = scope === "platform" ? ["platform"] : ["core", "hrms", "billing"];

  return (
    <section className="management-page notif-page">
      <div className="management-heading">
        <div className="page-heading">
          <h1>Notifications</h1>
          <p>Everything that happened in this {scope === "platform" ? "platform" : "workspace"} that involves you.</p>
        </div>
        <div className="notif-page-actions">
          <Link className="management-secondary-button" to={preferencesPath(scope)}>
            Preferences
          </Link>
          <button
            type="button"
            className="management-primary-button"
            disabled={unreadCount === 0}
            onClick={() => void markAllRead()}
          >
            Mark all as read
          </button>
        </div>
      </div>

      <div className="notif-filters">
        <div className="notif-tabs" role="group" aria-label="Read status">
          <button type="button" aria-pressed={!unreadOnly} className={!unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(false)}>
            All
          </button>
          <button type="button" aria-pressed={unreadOnly} className={unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(true)}>
            Unread ({unreadCount})
          </button>
        </div>

        {modules.length > 1 && (
          <select value={module} onChange={(event) => setModule(event.target.value)} aria-label="Filter by module">
            <option value="">All modules</option>
            {modules.map((key) => (
              <option key={key} value={key}>{MODULE_LABELS[key]}</option>
            ))}
          </select>
        )}
      </div>

      <div className="notif-page-card">
        {error && <p className="notif-error">{error}</p>}

        {!loading && items.length === 0 && !error ? (
          <p className="notif-empty">
            {unreadOnly ? "You're all caught up." : "No notifications yet."}
          </p>
        ) : (
          <ul className="notif-list">
            {items.map((item) => (
              <NotificationItem key={item.id} notification={item} showToggle />
            ))}
          </ul>
        )}

        {loading && <p className="notif-empty">Loading…</p>}

        {nextCursor && !loading && (
          <button type="button" className="management-secondary-button notif-more" onClick={() => { setLoading(true); setError(null); void load(nextCursor); }}>
            Load more
          </button>
        )}
      </div>
    </section>
  );
}
