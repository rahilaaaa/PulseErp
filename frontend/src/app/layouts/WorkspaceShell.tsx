import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { CompactSidebarContext } from "./sidebarContext";
import ThemeSwitch from "../ThemeSwitch";
import "./SidebarGroup.css";

const icons: Record<string, string> = {
  overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  modules: "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
  roles: "M12 2 3 6v6q1 7 9 10 8-3 9-10V6zM8 12l3 3 5-6",
  users: "M15 21v-2a6 6 0 0 0-12 0v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 3a4 4 0 0 1 0 8m1 3q5 1 4 7",
  "company-details": "M3 21h18M5 21V3h10v18m0-12h4v12M8 7h4m-4 4h4m-4 4h4",
  billing: "M2 5h20v14H2zM2 10h20M6 15h3",
  profile: "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M5 5l14 14M5 19 19 5",
  panel: "M3 4h18v16H3zM9 4v16",
};

export function NavIcon({ name, path }: { name: string; path?: string }) {
  return <svg width="18" height="18" aria-hidden="true" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    <path d={path || icons[name] || icons.modules} />
  </svg>;
}

const narrow = window.matchMedia("(width < 768px)");
function subscribe(notify: () => void) {
  narrow.addEventListener("change", notify);
  return () => narrow.removeEventListener("change", notify);
}

interface ShellProps {
  identity: ReactNode;
  navigation: ReactNode;
  account: ReactNode;
  utilities: ReactNode;
  platform?: boolean;
}

export default function WorkspaceShell({ identity, navigation, account, utilities, platform }: ShellProps) {
  const { key } = useLocation();
  const mobile = useSyncExternalStore(subscribe, () => narrow.matches);
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);
  const tooltip = useRef<HTMLSpanElement>(null);
  const compact = !mobile && collapsed;
  const nav = useRef<HTMLElement>(null);

  useEffect(() => {
    const resetDrawer = () => setOpen(false);
    narrow.addEventListener("change", resetDrawer);
    return () => narrow.removeEventListener("change", resetDrawer);
  }, []);

  useEffect(() => {
    const panel = drawer.current;
    panel?.close();
    if (tooltip.current) tooltip.current.hidden = true;
    return () => panel?.close();
  }, [key, mobile]);

  useEffect(() => {
    const selected = nav.current?.querySelector("a.active");
    const container = nav.current;
    if (!container || !selected || !selected.getClientRects().length) return;
    const box = container.getBoundingClientRect();
    const link = selected.getBoundingClientRect();
    if (link.bottom > box.bottom || link.top < box.top) {
      container.scrollTop += link.top - box.top - box.height / 2;
    }
  }, [key, navigation, compact, open]);

  function showTip(target: EventTarget) {
    const tip = tooltip.current;
    if (!tip || !compact || !(target instanceof Element)) return;
    const item = target.closest("a,button");
    const label = item?.getAttribute("aria-label") || item?.textContent;
    if (!item || !label) return;
    tip.textContent = label.trim();
    tip.style.top = Math.max(6, Math.min(window.innerHeight - 52, item.getBoundingClientRect().top)) + "px";
    tip.hidden = false;
  }
  function hideTip() {
    if (tooltip.current) tooltip.current.hidden = true;
  }

  const sidebar = (
    <aside className="workspace-sidebar" onFocus={e => showTip(e.target)} onBlur={hideTip}
      onMouseOver={e => showTip(e.target)} onMouseOut={hideTip}
      onKeyDown={e => { if (e.key === "Escape") hideTip(); }}
      onClick={e => {
        hideTip();
        if (compact && (e.target as Element).closest(".sidebar-group-toggle")) setCollapsed(false);
      }}>
      <div className="workspace-brand">
        <span className="brand-mark">P</span>
        <strong>Pulse</strong>
        {mobile && <button type="button" aria-label="Close navigation" onClick={() => drawer.current?.close()}>
          <NavIcon name="close" />
        </button>}
      </div>
      <nav ref={nav} aria-label={platform ? "Platform navigation" : "Workspace navigation"} onScroll={hideTip}>
        <div className="sidebar-section-label">{platform ? "Administration" : "Workspace"}</div>
        <CompactSidebarContext.Provider value={compact}>{navigation}</CompactSidebarContext.Provider>
      </nav>
      <div className="workspace-account">{account}</div>
    </aside>
  );
  return (
    <div className="workspace-shell" data-compact={compact}>
      <a className="skip-content" href="#workspace-content">Skip to content</a>
      {mobile ? (
        <dialog id="workspace-drawer" aria-label="Navigation" className="workspace-drawer" ref={drawer}
          onClose={() => setOpen(false)} onClick={e => { if (e.target === e.currentTarget) drawer.current?.close(); }}>
          {sidebar}
        </dialog>
      ) : sidebar}
      <span className="sidebar-tip" aria-hidden="true" ref={tooltip} hidden />
      <div className="workspace-body">
        <header className="workspace-bar">
          {mobile ? <button type="button" aria-controls="workspace-drawer" aria-expanded={open}
            aria-label="Open navigation" onClick={() => { drawer.current?.showModal(); setOpen(true); }}>
            <NavIcon name="menu" />
          </button> : <button type="button" aria-expanded={!compact}
            aria-label={compact ? "Expand navigation" : "Collapse navigation"}
            onClick={() => setCollapsed(!collapsed)}><NavIcon name="panel" /></button>}
          <div className="workspace-identity">{identity}</div>
          <div className="topbar-actions"><ThemeSwitch />{utilities}</div>
        </header>
        <main id="workspace-content" tabIndex={-1}><Outlet /></main>
      </div>
    </div>
  );
}
