
import { CatalogProvider } from "../../features/modules/CatalogProvider";
import { Fragment } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";

import { useAuth } from "../../features/auth/useAuth";
import { usePermissions } from "../../features/authorization/usePermissions";
import ProfileDropdown from "../../features/auth/components/ProfileDropdown";
import NotificationBell from "../../features/notifications/components/NotificationBell";
import { AssistantProvider } from "../../features/assistant/AssistantContext";
import AskPulseButton from "../../features/assistant/AskPulseButton";
import AskPulseLink from "../../features/assistant/AskPulseLink";
import { NotificationProvider } from "../../features/notifications/NotificationContext";
import { useCatalog } from "../../features/modules/useCatalog";
import { hrmsIcon } from "../../features/hrms/navigation";
import { projectManagementIcon } from "../../features/project-management/navigation";
import { accessDescriptors, hasAccess } from "../navigation/access";
import type { AccessDescriptor } from "../navigation/access";
import SidebarGroup from "./SidebarGroup";
import WorkspaceShell, { NavIcon } from "./WorkspaceShell";



function formatModuleName(moduleKey: string): string {
  return moduleKey
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export default function DashboardLayout() {
  return <CatalogProvider><WorkspaceLayout /></CatalogProvider>;
}

function WorkspaceLayout() {
  const { user, activeCompany, companies } = useAuth();

  const {
    loading: permissionsLoading,
    hasPermission,
    error: permissionsError,
  } = usePermissions();

  const { modules: catalog, loading: modulesLoading } = useCatalog();
  const modules = catalog.filter((item) => item.installation_status === "installed" &&
    item.is_enabled && item.can_access && item.status === "available");
  const { pathname } = useLocation();
  const canSwitch = companies.filter(item => item.status === "active" && item.company_status === "active").length > 1;
  const rules: readonly AccessDescriptor[] = accessDescriptors;
  const visible = (placement: "main" | "hrms" | "project") =>
    rules.filter((rule) => rule.placement === placement &&
      (!permissionsError || (rule.permissions.length === 0 && !rule.module)) &&
      hasAccess(rule, hasPermission, modules, Boolean(activeCompany)));
  const personalLinks = visible("main").filter((rule) => rule.module);
  const hrmsManagement = visible("hrms");
  const projectManagement = visible("project");

  return (
    // Keyed by company: switching company starts a fresh, company-only feed.
    <NotificationProvider key={activeCompany?.id ?? "none"} scope="company">
      <AssistantProvider key={user?.id}>
      <WorkspaceShell
        identity={canSwitch ? (
          <Link to="/companies" title="Switch workspace">{activeCompany?.name || "Select workspace"} <span aria-hidden="true">&#8645;</span></Link>
        ) : activeCompany?.name || "Pulse Workspace"}
        navigation={<>
          {!permissionsLoading && (
            <>
              {visible("main").filter((rule) => !rule.module).map((rule) =>
                <Fragment key={rule.id}>
                  <NavLink aria-label={rule.label} to={rule.path} end={rule.end}><NavIcon name={rule.id} path={rule.icon} /><span>{rule.label}</span></NavLink>
                  {rule.id === "overview" && <AskPulseLink />}
                </Fragment>)}
              {personalLinks.map((rule) =>
                <NavLink key={rule.id} aria-label={rule.label} to={rule.path} end={rule.end}
                  aria-current={rule.id === "my-tasks" && !projectManagement.some((entry) => entry.id === "task-board") && pathname.startsWith("/projects/tasks/") ? "page" : undefined}
                  className={({ isActive }) => isActive || (rule.id === "my-tasks" && !projectManagement.some((entry) => entry.id === "task-board") && pathname.startsWith("/projects/tasks/")) ? "active" : undefined}>
                  <NavIcon name={rule.id} path={rule.icon} /><span>{rule.label}</span>
                </NavLink>)}

              {!modulesLoading && (hrmsManagement.length > 0 || projectManagement.length > 0 || modules.some((module) => !["hrms", "project_management"].includes(module.key))) && (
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
        utilities={<><AskPulseButton /><NotificationBell /><ProfileDropdown /></>}
      />
      </AssistantProvider>
    </NotificationProvider>
  );
}
