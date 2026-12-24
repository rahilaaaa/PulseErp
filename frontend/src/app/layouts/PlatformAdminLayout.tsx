import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../features/auth/AuthContext";
import { NotificationProvider } from "../../features/notifications/NotificationContext";
import NotificationBell from "../../features/notifications/components/NotificationBell";
import WorkspaceShell, { NavIcon } from "./WorkspaceShell";
import "./PlatformAdminLayout.css";

const links = [
  ["overview", "Overview", "overview"],
  ["companies", "Companies", "company-details"],
  ["modules", "Modules", "modules"],
  ["billing", "Billing & Subscriptions", "billing"],
];

export default function PlatformAdminLayout() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch {
      // AuthContext handles local authentication cleanup.
    }
  };
  const displayName = [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.email || "Platform Administrator";

  return (
    <NotificationProvider scope="platform">
      <WorkspaceShell platform identity="Platform Administration"
        navigation={links.map(([path, label, icon]) => (
          <NavLink key={path} to={`/platform-admin/${path}`} aria-label={label}>
            <NavIcon name={icon} /><span>{label}</span>
          </NavLink>
        ))}
        account={<>
          <div className="pa-user">
            <strong>{displayName}</strong>
            <small>{user?.email}</small>
          </div>
          <button type="button" aria-label="Sign out" onClick={handleLogout}>
            <NavIcon name="logout" path="M9 3H4v18h5m-1-9h13m-5-5 5 5-5 5" />
            <span>Sign out</span>
          </button>
        </>}
        utilities={<><NotificationBell /><span className="pa-avatar" title={displayName}>
          {displayName.charAt(0).toUpperCase()}</span></>}
      />
    </NotificationProvider>
  );
}
