import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { usePermissions } from "../../authorization/PermissionContext";
import { useNotifications } from "../NotificationContext";
import { historyPath, preferencesPath } from "../utils";
import NotificationItem from "./NotificationItem";

import "./Notifications.css";

export default function NotificationBell() {
  const { scope, unreadCount, latest, loading, markAllRead } = useNotifications();
  const { hasPermission } = usePermissions();
  // Platform Admin feed has no permission check; company members need one.
  const canManagePreferences =
    scope === "platform" || hasPermission("notifications.preferences.manage");
  const [open, setOpen] = useState(false);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (ref.current && !ref.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape" && ref.current?.querySelector(".notif-panel")) {
        ref.current.querySelector<HTMLButtonElement>(".notif-bell-button")?.focus();
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  const items = unreadOnly ? latest.filter((item) => !item.is_read) : latest;
  const badge = unreadCount > 99 ? "99+" : String(unreadCount);

  return (
    <div className="notif-bell" ref={ref}>
      <button
        type="button"
        className="notif-bell-button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={
          unreadCount > 0
            ? `Notifications, ${unreadCount} unread`
            : "Notifications"
        }
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {unreadCount > 0 && <span className="notif-badge">{badge}</span>}
      </button>

      {open && (
        <div className="notif-panel" role="dialog" aria-label="Notifications">
          <div className="notif-panel-header">
            <strong>Notifications</strong>
            <button
              type="button"
              className="notif-link-button"
              disabled={unreadCount === 0}
              onClick={() => void markAllRead()}
            >
              Mark all as read
            </button>
          </div>

          <div className="notif-tabs" role="group" aria-label="Read status">
            <button type="button" aria-pressed={!unreadOnly} className={!unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(false)}>
              All
            </button>
            <button type="button" aria-pressed={unreadOnly} className={unreadOnly ? "active" : ""} onClick={() => setUnreadOnly(true)}>
              Unread{unreadCount > 0 ? ` (${badge})` : ""}
            </button>
          </div>

          {loading ? (
            <p className="notif-empty">Loading…</p>
          ) : items.length === 0 ? (
            <p className="notif-empty">
              {unreadOnly ? "You're all caught up." : "No notifications yet."}
            </p>
          ) : (
            <ul className="notif-list">
              {items.map((item) => (
                <NotificationItem key={item.id} notification={item} onOpen={() => setOpen(false)} />
              ))}
            </ul>
          )}

          <div className="notif-panel-footer">
            <Link to={historyPath(scope)} onClick={() => setOpen(false)}>
              View all
            </Link>
            {canManagePreferences && (
              <Link to={preferencesPath(scope)} onClick={() => setOpen(false)}>
                Settings
              </Link>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
