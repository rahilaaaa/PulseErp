import { useContext, useId, useState } from "react";
import { CompactSidebarContext } from "./sidebarContext";
import { NavLink, useLocation } from "react-router-dom";

export interface SidebarLink {
  label: string;
  path: string;
  icon: string;
  end?: boolean;
}

interface SidebarGroupProps {
  label: string;
  basePath: string;
  icon: string;
  links: readonly SidebarLink[];
}

function NavigationIcon({ path }: { path: string }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
      strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}

export default function SidebarGroup({ label, icon, links }: SidebarGroupProps) {
  const { key, pathname } = useLocation();
  const taskDetail = pathname.startsWith("/projects/tasks/");
  const active = links.some(({ path, end }) => pathname === path || (!end && pathname.startsWith(`${path}/`)) || (taskDetail && path === "/projects/task-board"));
  const id = useId();
  const compact = useContext(CompactSidebarContext);
  const [expanded, setExpanded] = useState(active);

  const [location, setLocation] = useState({ active, key });
  if (location.active !== active || location.key !== key) {
    setLocation({ active, key });
    if (active) setExpanded(true);
  }

  return (
    <div className="sidebar-group">
      <button type="button" className="sidebar-group-toggle" aria-label={label} aria-expanded={expanded && !compact}
        aria-controls={id} data-active={active}
        onClick={() => setExpanded(current => compact || !current)}>
        <NavigationIcon path={icon} />
        <span>{label}</span>
        <NavigationIcon path="m9 6 6 6-6 6" />
      </button>
      <ul className="sidebar-group-links" id={id} hidden={!expanded || compact}>
        {links.map(({ label: linkLabel, path, icon: linkIcon, end }) => (
          <li key={path}><NavLink to={path} end={end}
            aria-current={taskDetail && path === "/projects/task-board" ? "page" : undefined}
            className={({ isActive }) => isActive || (taskDetail && path === "/projects/task-board") ? "active" : undefined}>
            <NavigationIcon path={linkIcon} />
            <span>{linkLabel}</span>
          </NavLink></li>
        ))}
      </ul>
    </div>
  );
}
