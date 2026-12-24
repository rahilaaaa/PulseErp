import { useEffect, useRef, useState } from "react";

import {
  getNotificationPreferences,
  updateNotificationPreferences,
} from "../api";
import { useNotifications } from "../NotificationContext";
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
  const generation = useRef(0);

  useEffect(() => {
    const load = async () => {
      const request = ++generation.current;
      setItems([]);
      setLoading(true);
      setSaving(false);
      setError(null);
      setMessage(null);
      try {
        const preferences = await getNotificationPreferences(scope);
        if (request === generation.current) setItems(preferences);
      } catch {
        if (request === generation.current) setError("Could not load your preferences.");
      } finally {
        if (request === generation.current) setLoading(false);
      }
    };

    void load();
    if (scope === "company") window.addEventListener("company-modules-updated", load);
    return () => window.removeEventListener("company-modules-updated", load);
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
    const request = generation.current;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const saved = await updateNotificationPreferences(
        scope,
        items.map(({ event_type, in_app, email }) => ({ event_type, in_app, email })),
      );
      if (request !== generation.current) return;
      setItems(saved);
      setMessage("Preferences saved.");
    } catch {
      if (request === generation.current) {
        setError("Could not save your preferences. Reload the page to check available notifications.");
      }
    } finally {
      if (request === generation.current) setSaving(false);
    }
  };

  const groups = new Map<string, { label: string; events: NotificationPreference[] }>();
  for (const item of items) {
    const group = groups.get(item.module) ?? {
      label: item.module_label ?? MODULE_LABELS[item.module] ?? item.module,
      events: [],
    };
    group.events.push(item);
    groups.set(item.module, group);
  }

  return (
    <section className="management-page notif-page">
      <div className="management-heading">
        <div className="page-heading">
          <h1>Notification preferences</h1>
          {scope === "company" && (
            <p>Your choices apply across companies. Available notifications depend on the modules enabled in this workspace and your permissions.</p>
          )}
        </div>
        <button
          type="button"
          className="management-primary-button"
          disabled={loading || saving || !items.length}
          onClick={() => void save()}
        >
          {saving ? "Saving…" : "Save preferences"}
        </button>
      </div>

      {error && <p className="notif-error">{error}</p>}
      {message && <p className="notif-success">{message}</p>}

      {loading ? (
        <p className="notif-empty">Loading…</p>
      ) : !items.length ? (
        !error && <p className="notif-empty">No notification preferences are available.</p>
      ) : (
        Array.from(groups, ([module, { label, events }]) => (
          <div key={module} className="notif-page-card notif-pref-group" role="region" tabIndex={0} aria-label={label}>
            <h2>{label}</h2>
            <table className="notif-pref-table">
              <thead>
                <tr>
                  <th>Notification</th>
                  <th>In app</th>
                  <th>Email</th>
                </tr>
              </thead>
              <tbody>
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
                        disabled={saving || item.mandatory}
                        title={item.mandatory ? "Always shown, because it is about you or needs attention." : undefined}
                        aria-label={`${item.label} in app`}
                        onChange={(event) => update(item.event_type, "in_app", event.target.checked)}
                      />
                    </td>
                    <td>
                      <input
                        type="checkbox"
                        checked={item.email}
                        disabled={saving}
                        aria-label={`${item.label} by email`}
                        onChange={(event) => update(item.event_type, "email", event.target.checked)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))
      )}
    </section>
  );
}
