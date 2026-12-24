
import { useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { usePermissions } from "../../features/authorization/PermissionContext";
import ProfileDropdown from "../../features/auth/components/ProfileDropdown";
import NotificationBell from "../../features/notifications/components/NotificationBell";
import { NotificationProvider } from "../../features/notifications/NotificationContext";
import { getAvailableModules } from "../../features/modules/api";
import { hrmsIcon } from "../../features/hrms/navigation";
import { projectManagementIcon } from "../../features/project-management/navigation";
import { accessDescriptors, hasAccess } from "../navigation/access";
import type { AccessDescriptor } from "../navigation/access";
import SidebarGroup from "./SidebarGroup";
import WorkspaceShell, { NavIcon } from "./WorkspaceShell";

import type { AvailableModule } from "../../features/modules/types";

function formatModuleName(moduleKey: string): string {
  return moduleKey
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export default function DashboardLayout() {
  const { activeCompany, companies } = useAuth();

  const {
    loading: permissionsLoading,
    hasPermission,
    error: permissionsError,
  } = usePermissions();

  const [modules, setModules] = useState<AvailableModule[]>([]);
  const [modulesCompanyId, setModulesCompanyId] = useState<number | null>(null);
  const [modulesLoading, setModulesLoading] = useState(true);
  const { pathname } = useLocation();
  const canSwitch = companies.filter(item => item.status === "active" && item.company_status === "active").length > 1;
  const availableModules = !modulesLoading && modulesCompanyId === activeCompany?.id ? modules : [];
  const rules: readonly AccessDescriptor[] = accessDescriptors;
  const visible = (placement: "main" | "hrms" | "project") =>
    rules.filter((rule) => rule.placement === placement &&
      (!permissionsError || (rule.permissions.length === 0 && !rule.module)) &&
      hasAccess(rule, hasPermission, availableModules, Boolean(activeCompany)));
  const personalLinks = visible("main").filter((rule) => rule.module);
  const hrmsManagement = visible("hrms");
  const projectManagement = visible("project");

  useEffect(() => {
    let active = true;
    let requestId = 0;

    async function loadEnabledModules() {
      const currentRequestId = ++requestId;

      if (!activeCompany?.id) {
        setModules([]);
        setModulesCompanyId(null);
        setModulesLoading(false);
        return;
      }

      try {
        const result = await getAvailableModules();

        if (!active || currentRequestId !== requestId) {
          return;
        }

        setModules(
          result.filter(
            (module) =>
              module.installation_status === "installed" &&
              module.is_enabled === true &&
              module.can_access === true &&
              module.status === "available",
          ),
        );
        setModulesCompanyId(activeCompany.id);
      } catch (error) {
        console.error("Failed to load enabled modules:", error);

        if (active && currentRequestId === requestId) {
          setModules([]);
          setModulesCompanyId(activeCompany.id);
        }
      } finally {
        if (active && currentRequestId === requestId) {
          setModulesLoading(false);
        }
      }
    }

    setModulesLoading(true);
    void loadEnabledModules();

    // Refresh the sidebar whenever a company module changes.
    const handleModulesUpdated = () => {
      setModulesLoading(true);
      setModules([]);
      void loadEnabledModules();
    };

    window.addEventListener(
      "company-modules-updated",
      handleModulesUpdated,
    );

    return () => {
      active = false;

      window.removeEventListener(
        "company-modules-updated",
        handleModulesUpdated,
      );
    };
  }, [activeCompany?.id]);

  return (
    // Keyed by company: switching company starts a fresh, company-only feed.
    <NotificationProvider key={activeCompany?.id ?? "none"} scope="company">
      <WorkspaceShell
        identity={canSwitch ? (
          <Link to="/companies" title="Switch workspace">{activeCompany?.name || "Select workspace"} <span aria-hidden="true">&#8645;</span></Link>
        ) : activeCompany?.name || "Pulse Workspace"}
        navigation={<>
          {!permissionsLoading && (
            <>
              {visible("main").filter((rule) => !rule.module).map((rule) =>
                <NavLink key={rule.id} aria-label={rule.label} to={rule.path} end={rule.end}><NavIcon name={rule.id} path={rule.icon} /><span>{rule.label}</span></NavLink>)}
              {personalLinks.map((rule) =>
                <NavLink key={rule.id} aria-label={rule.label} to={rule.path} end={rule.end}
                  aria-current={rule.id === "my-tasks" && !projectManagement.some((entry) => entry.id === "task-board") && pathname.startsWith("/projects/tasks/") ? "page" : undefined}
                  className={({ isActive }) => isActive || (rule.id === "my-tasks" && !projectManagement.some((entry) => entry.id === "task-board") && pathname.startsWith("/projects/tasks/")) ? "active" : undefined}>
                  <NavIcon name={rule.id} path={rule.icon} /><span>{rule.label}</span>
                </NavLink>)}

              {!modulesLoading && modulesCompanyId === activeCompany?.id && (hrmsManagement.length > 0 || projectManagement.length > 0 || modules.some((module) => !["hrms", "project_management"].includes(module.key))) && (
                <div className="sidebar-module-section">
                  <div className="sidebar-section-label">
                    Modules
                  </div>

                    {modules.map((module) => module.key === "hrms" ? (
                      hrmsManagement.length > 0 ? <SidebarGroup key={module.key} label="HRMS" basePath="/hrms" icon={hrmsIcon}
                        links={hrmsManagement.map((rule) => ({ ...rule, icon: rule.icon ?? "" }))} /> : null
                    ) : module.key === "project_management" ? (
                      projectManagement.length > 0 ? <SidebarGroup key={module.key} label="Project Management"
                        basePath="/projects" icon={projectManagementIcon} links={projectManagement.map((rule) => ({ ...rule, icon: rule.icon ?? "" }))} /> : null
                    ) : (
                      <NavLink key={module.key} aria-label={formatModuleName(module.key)} to={`/workspace-modules/${encodeURIComponent(module.key)}`}>
                        <NavIcon name="modules" /><span>{formatModuleName(module.key)}</span>
                      </NavLink>
                    ))}
                </div>
              )}
            </>
          )}
        </>}
        account={<NavLink to="/profile" aria-label="My Profile"><NavIcon name="profile" /><span>My Profile</span></NavLink>}
        utilities={<><NotificationBell /><ProfileDropdown /></>}
      />
    </NotificationProvider>
  );
}
