
import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";

import { getAvailableModules } from "../api";
import { useAuth } from "../../auth/AuthContext";
import { usePermissions } from "../../authorization/PermissionContext";

import type { AvailableModule } from "../types";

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
  const { moduleKey } = useParams<{ moduleKey: string }>();
  const { activeCompany } = useAuth();
  const { hasPermission } = usePermissions();

  const [modules, setModules] = useState<AvailableModule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;

    setModules([]);
    setLoading(true);
    setError(false);

    getAvailableModules()
      .then((result) => {
        if (active) {
          setModules(result);
        }
      })
      .catch(() => {
        if (active) {
          setError(true);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [activeCompany?.id]);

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
