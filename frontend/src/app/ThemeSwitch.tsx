import { useSyncExternalStore } from "react";

const key = "pulse.ui.theme";
const theme = () => document.documentElement.dataset.theme === "light" ? "light" : "dark";

function apply(value: string) {
  const root = document.documentElement;
  root.dataset.switching = "";
  root.dataset.theme = value;
  requestAnimationFrame(() => requestAnimationFrame(() => delete root.dataset.switching));
  window.dispatchEvent(new Event(key));
}

function subscribe(notify: () => void) {
  function sync(event: StorageEvent) {
    if (event.key === key && (event.newValue === "dark" || event.newValue === "light")) {
      apply(event.newValue);
    }
  }
  window.addEventListener(key, notify);
  window.addEventListener("storage", sync);
  return () => {
    window.removeEventListener(key, notify);
    window.removeEventListener("storage", sync);
  };
}

export default function ThemeSwitch({ placement = "shell" }: { placement?: "guest" | "shell" }) {
  const dark = useSyncExternalStore(subscribe, theme) === "dark";
  const next = dark ? "light" : "dark";
  const label = `Switch to ${next} theme`;
  return (
    <button className={`theme-switch theme-switch-${placement}`} type="button" title={label}
      aria-label={label} onClick={() => {
        apply(next);
        try { localStorage.setItem(key, next); } catch { /* Keep the in-memory choice. */ }
      }}>
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        {dark ? <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" /></>
          : <path d="M21 13a9 9 0 1 1-10-10 7 7 0 0 0 10 10Z" />}
      </svg>
    </button>
  );
}
