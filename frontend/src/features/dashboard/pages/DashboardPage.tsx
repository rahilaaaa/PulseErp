import PageHeader from "../../../shared/components/PageHeader";

import { useEffect, useState } from "react";

import HrmsDashboardPage from "../../hrms/pages/HrmsDashboardPage";
import { usePermissions } from "../../authorization/PermissionContext";
import { getAvailableModules, getCompanyModules } from "../../modules/api";
import { getCompanyInvitations } from "../../members/api/invitations";
import { getCompanyMembers } from "../../members/api/memberships";
import { useAuth } from "../../auth/AuthContext";
import { isHrmsAvailable } from "../../hrms/navigation";
import { isProjectManagementAvailable } from "../../project-management/navigation";
import AssignedTasksWidget from "./AssignedTasksWidget";

import type { CompanyModule } from "../../modules/types";
import type { CompanyInvitation } from "../../members/types/invitations";
import type { CompanyMember } from "../../members/types/memberships";

const moduleNames: Record<string, string> = {
  hrms: "Human Resource Management",
  project_management: "Project Management",
};

const moduleDescriptions: Record<string, string> = {
  hrms: "Manage employees, attendance, leave and HR operations.",
  project_management: "Manage projects, tasks and team activities.",
};

function formatModuleName(moduleKey: string): string {
  return (
    moduleNames[moduleKey] ??
    moduleKey.replaceAll("_", " ").replace(/\b\w/g, (char) =>
      char.toUpperCase(),
    )
  );
}

export default function DashboardPage() {
  const { activeCompany } = useAuth();
  const { permissions, loading, error } = usePermissions();
  if (loading || error) return null;
  return <CompanyDashboard key={`${activeCompany?.id}:${permissions.join("|")}`} />;
}

function CompanyDashboard() {
  const { user, activeCompany } = useAuth();

  const { hasPermission, hasAnyPermission, loading: permissionsLoading } = usePermissions();
  const canViewUsers = hasPermission("users.view");
  const canViewModules = hasPermission("modules.view");
  const canViewOwnTasks = hasPermission("project_management.tasks.view_own");
  const canViewHrms = hasAnyPermission([
    "hrms.employee.view", "hrms.attendance.view", "hrms.attendance.check_in",
    "hrms.attendance.check_out", "hrms.leave.view", "hrms.holiday.view",
  ]);
  const [hrmsAvailable, setHrmsAvailable] = useState(false);
  const [projectManagementAvailable, setProjectManagementAvailable] = useState(false);
  const [availabilityLoading, setAvailabilityLoading] = useState(true);
  const [moduleRevision, setModuleRevision] = useState(0);
  useEffect(() => {
    const refresh = () => { setHrmsAvailable(false); setProjectManagementAvailable(false); setAvailabilityLoading(true); setModuleRevision(value => value + 1); };
    window.addEventListener("company-modules-updated", refresh);
    return () => window.removeEventListener("company-modules-updated", refresh);
  }, []);
  const [modules, setModules] = useState<CompanyModule[]>([]);
  const [members, setMembers] = useState<CompanyMember[]>([]);
  const [invitations, setInvitations] = useState<CompanyInvitation[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    if (permissionsLoading) return;
    setAvailabilityLoading(true);
    void getAvailableModules().then(items => {
      if (mounted) { setHrmsAvailable(items.some(isHrmsAvailable)); setProjectManagementAvailable(items.some(isProjectManagementAvailable)); }
    }).catch(() => { if (mounted) { setHrmsAvailable(false); setProjectManagementAvailable(false); } })
      .finally(() => { if (mounted) setAvailabilityLoading(false); });

    async function loadDashboard() {
      setLoading(true);
      setError("");

      try {
        const [moduleData, memberData, invitationData] =
          await Promise.all([
            canViewModules ? getCompanyModules() : Promise.resolve([]),
            canViewUsers ? getCompanyMembers() : Promise.resolve([]),
            canViewUsers ? getCompanyInvitations() : Promise.resolve([]),
          ]);

        if (!mounted) return;

        setModules(moduleData);
        setMembers(memberData);
        setInvitations(invitationData);
      } catch {
        if (mounted) {
          setError("Unable to load dashboard information.");
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    void loadDashboard();

    return () => {
      mounted = false;
    };
  }, [activeCompany?.id, canViewUsers, canViewModules, permissionsLoading, moduleRevision]);

  const enabledModules = modules.filter(
    (module) =>
      module.status === "installed" &&
      module.is_enabled,
  );

  const totalUsers = members.filter(
    (member) => member.status !== "removed",
  ).length;

  const activeUsers = members.filter(
    (member) => member.status === "active",
  ).length;

  const pendingInvitations = invitations.filter(
    (invitation) => invitation.status === "pending",
  ).length;

  const summaryCards = [
    {
      title: "Total users",
      value: totalUsers,
      description: "Company members",
      icon: "users",
    },
    {
      title: "Active users",
      value: activeUsers,
      description: "Active memberships",
      icon: "user-check",
    },
    {
      title: "Pending invitations",
      value: pendingInvitations,
      description: "Awaiting acceptance",
      icon: "mail",
    },
    {
      title: "Enabled modules",
      value: enabledModules.length,
      description: "Currently active modules",
      icon: "blocks",
    },
  ].filter(card => card.icon === "blocks" ? canViewModules : canViewUsers);

  return (
    <section className="dashboard-page">
      <PageHeader title="Overview" description={`Welcome back, ${user?.first_name || user?.email || "User"}. Here's an overview of your workspace.`} />

      {summaryCards.length > 0 && <div className="dashboard-summary-grid">
        {summaryCards.map((card) => (
          <article
            className="dashboard-summary-card"
            key={card.title}
          >
            <div className="dashboard-summary-header">
              <span>{card.title}</span>

              <span
                className="dashboard-summary-icon"
                aria-hidden="true"
              >
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
                  strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.7">
                  {card.icon === "users" && <path d="M3 20a6 6 0 0 1 12 0M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4a3 3 0 0 1 0 6m1 4q4 1 4 6" />}
                  {card.icon === "user-check" && <path d="M3 20a6 6 0 0 1 12 0M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M15 12l2 2 5-5" />}
                  {card.icon === "mail" && <path d="M3 5h18v14H3zM3 6l9 7 9-7" />}
                  {card.icon === "blocks" && <path d="M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10" />}
                </svg>
              </span>
            </div>

            <strong>{loading ? <span className="erp-skeleton" aria-label="Loading" role="status" /> : card.value}</strong>

            <p>{card.description}</p>
          </article>
        ))}
      </div>}

      {error && (
        <div className="message error-message" role="alert">
          {error}
        </div>
      )}

      {hrmsAvailable && canViewHrms && <HrmsDashboardPage key={activeCompany?.id} embedded />}

      {projectManagementAvailable && canViewOwnTasks && <AssignedTasksWidget key={`${activeCompany?.id}:${moduleRevision}`} />}

      {!availabilityLoading && !(hrmsAvailable && canViewHrms) && !(projectManagementAvailable && canViewOwnTasks) && !canViewUsers && !canViewModules && (
        <div className="dashboard-card dashboard-empty">
          <h2>Welcome to your workspace</h2>
          <p>There is no Overview information available with your current access. You can still use the features listed in the navigation.</p>
        </div>
      )}

      {canViewModules && <div className="dashboard-section">
        <div className="dashboard-section-heading">
          <div>
            <h2>Your modules</h2>

            <p>
              Modules installed and enabled for your company.
            </p>
          </div>

          {!loading && !error && (
            <span className="dashboard-module-count">
              {enabledModules.length}{" "}
              {enabledModules.length === 1 ? "module" : "modules"}
            </span>
          )}
        </div>

        {loading && (
          <div className="dashboard-card dashboard-state">
            <p>Loading dashboard information...</p>
          </div>
        )}

        {!loading && !error && enabledModules.length === 0 && (
          <div className="dashboard-card dashboard-empty">
            <h3>No enabled modules</h3>

            <p>
              Your company has no enabled modules currently.
              Visit the Modules page to install or enable modules.
            </p>
          </div>
        )}

        {!loading && !error && enabledModules.length > 0 && (
          <div className="dashboard-modules-grid">
            {enabledModules.map((module) => (
              <article
                className="dashboard-module-card"
                key={module.module_key}
              >
                <div className="dashboard-module-header">
                  <div className="dashboard-module-icon">
                    {formatModuleName(module.module_key)
                      .charAt(0)
                      .toUpperCase()}
                  </div>

                  <span className="dashboard-module-status">
                    Active
                  </span>
                </div>

                <h3>{formatModuleName(module.module_key)}</h3>

                <p>
                  {moduleDescriptions[module.module_key] ??
                    "Access your company's module features and operations."}
                </p>

                <div className="dashboard-module-footer">
                  <span>Installed</span>

                  <span>
                    {module.installed_at
                      ? new Date(
                          module.installed_at,
                        ).toLocaleDateString()
                      : "—"}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>}
    </section>
  );
}
