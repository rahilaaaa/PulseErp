import { useNavigate } from "react-router-dom";

import { useNotifications } from "../NotificationContext";
import { MODULE_LABELS, timeAgo } from "../utils";

import type { AppNotification } from "../types";

interface Props {
  notification: AppNotification;
  onOpen?: () => void;
  showToggle?: boolean;
}

/** One notification row. Clicking marks it read and opens its record. */
export default function NotificationItem({
  notification,
  onOpen,
  showToggle = false,
}: Props) {
  const navigate = useNavigate();
  const { markRead } = useNotifications();

  const open = async () => {
    try {
      await markRead(notification);
    } catch (error) {
      console.error("Failed to mark notification read:", error);
    }
    onOpen?.();
    if (notification.link) {
      navigate(notification.link);
    }
  };

  return (
    <li className={`notif-item ${notification.is_read ? "" : "unread"}`}>
      <button type="button" className="notif-item-main" onClick={() => void open()}>
        <span className="notif-dot" aria-hidden="true" />
        <span className="notif-text">
          <strong>{notification.title}</strong>
          {notification.body && <span className="notif-body">{notification.body}</span>}
          <small>
            {MODULE_LABELS[notification.module] ?? notification.module}
            {" · "}
            {timeAgo(notification.created_at)}
          </small>
        </span>
      </button>

      {showToggle && (
        <button
          type="button"
          className="notif-toggle"
          onClick={() => void markRead(notification, !notification.is_read)}
        >
          {notification.is_read ? "Mark unread" : "Mark read"}
        </button>
      )}
    </li>
  );
}
