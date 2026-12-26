

import { Link, Navigate, useParams } from "react-router-dom";

import { useCatalog } from "../useCatalog";
import { useAuth } from "../../auth/useAuth";
import { usePermissions } from "../../authorization/usePermissions";



function formatModuleName(moduleKey: string): string {
  return moduleKey
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

const descriptions: Record<string, string> = {
  hrms: "Manage employees, attendance, leave and HR operations.",
  project_management: "Manage projects, tasks and team activities.",
};

export default function ModuleLandingPage() {
  const { activeCompany } = useAuth();
  return <ModuleLanding key={activeCompany?.id} />;
}

function ModuleLanding() {
  const { activeCompany } = useAuth();
  const { moduleKey } = useParams<{ moduleKey: string }>();
  const { hasPermission } = usePermissions();

  const { modules, loading, error } = useCatalog();

  if (loading) {
    return (
      <div className="page-loading">
        <span className="spinner" />
        <p>Loading module...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="message error-message" role="alert">
        Unable to verify module access. Please try again.
      </div>
    );
  }

  const module = modules.find(
    (item) =>
      item.key === moduleKey &&
      item.installation_status === "installed" &&
      item.is_enabled && item.can_access,
  );

  if (!module) {
    return <Navigate to="/dashboard" replace />;
  }

  const name = module.name || formatModuleName(module.key);

  return (
    <section className="dashboard-page">
      <div className="page-heading dashboard-heading">
        <div>
          <span className="modules-eyebrow">
            WORKSPACE MODULE
          </span>

          <h1>{name}</h1>

          <p>
            {descriptions[module.key] ??
              `Welcome to the ${name} workspace.`}
          </p>
        </div>
      </div>

      <div className="dashboard-card">
        <div className="dashboard-section-heading">
          <div>
            <h2>{name} overview</h2>

            <p>
              This module is installed and enabled for{" "}
              {activeCompany?.name || "your company"}.
            </p>
          </div>

          <span className="dashboard-module-status">
            Active
          </span>
        </div>

        <p>
          {module.key === "hrms"
            ? "HRMS is enabled. Your company role needs the relevant HRMS view permissions before you can open employee, attendance, leave, or holiday pages. Ask your company administrator to assign them in Roles & Permissions."
            : "The module landing page is ready. Its dedicated management features can be added here."}
        </p>

        {module.key === "hrms" && hasPermission("roles.view") && <p><Link to="/roles">Roles & Permissions</Link></p>}
        <Link to="/modules">
          Manage modules
        </Link>
      </div>
    </section>
  );
}
