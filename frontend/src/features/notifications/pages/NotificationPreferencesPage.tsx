import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useEffect, useState } from "react";

import {
  getNotificationPreferences,
  updateNotificationPreferences,
} from "../api";
import { useNotifications } from "../useNotifications";
import { MODULE_LABELS } from "../utils";

import type { NotificationPreference } from "../types";

import "../components/Notifications.css";

export default function NotificationPreferencesPage() {
  const { scope } = useNotifications();
  const [items, setItems] = useState<NotificationPreference[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getNotificationPreferences(scope)
      .then(setItems)
      .catch(() => setError("Could not load your preferences."))
      .finally(() => setLoading(false));
  }, [scope]);

  const update = (eventType: string, field: "in_app" | "email", value: boolean) => {
    setMessage(null);
    setItems((current) =>
      current.map((item) =>
        item.event_type === eventType ? { ...item, [field]: value } : item,
      ),
    );
  };

  const save = async () => {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const saved = await updateNotificationPreferences(
        scope,
        items.map(({ event_type, in_app, email }) => ({ event_type, in_app, email })),
      );
      setItems(saved);
      setMessage("Preferences saved.");
    } catch {
      setError("Could not save your preferences.");
    } finally {
      setSaving(false);
    }
  };

  const groups = items.reduce<Record<string, NotificationPreference[]>>((acc, item) => {
    (acc[item.module] ??= []).push(item);
    return acc;
  }, {});

  return (
    <section className="management-page notif-page">
      <div className="management-heading">
        <div className="page-heading">
          <h1>Notification preferences</h1>
          <p>These choices apply in every company you belong to.</p>
        </div>
        <button
          type="button"
          className="management-primary-button"
          disabled={loading || saving}
          onClick={() => void save()}
        >
          {saving ? "Saving…" : "Save preferences"}
        </button>
      </div>

      {error && <p className="notif-error">{error}</p>}
      {message && <p className="notif-success">{message}</p>}

      {loading ? (
        <p className="notif-empty">Loading…</p>
      ) : (
        Object.entries(groups).map(([module, events]) => (
          <div key={module} className="notif-page-card notif-pref-group" role="region" tabIndex={0} aria-label={MODULE_LABELS[module] ?? module}>
            <h2>{MODULE_LABELS[module] ?? module}</h2>
            <table className="notif-pref-table">
              <thead>
                <tr>
                  <th>Notification</th>
                  <th>In app</th>
                  <th>Email</th>
                </tr>
              </thead>
              <PaginatedRows><tbody>
                {events.map((item) => (
                  <tr key={item.event_type}>
                    <td>
                      <strong>{item.label}</strong>
                      <span>{item.description}</span>
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        checked={item.in_app}
                        disabled={item.mandatory}
                        title={item.mandatory ? "Always shown, because it is about you or needs attention." : undefined}
                        aria-label={`${item.label} in app`}
                        onChange={(event) => update(item.event_type, "in_app", event.target.checked)}
                      />
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        checked={item.email}
                        aria-label={`${item.label} by email`}
                        onChange={(event) => update(item.event_type, "email", event.target.checked)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody></PaginatedRows>
            </table>
          </div>
        ))
      )}
    </section>
  );
}
