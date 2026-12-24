
import { Link, Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { usePermissions } from "../../features/authorization/PermissionContext";
import { accessRule, hasRequiredPermissions } from "../navigation/access";
import type { AccessId } from "../navigation/access";

interface ProtectedPermissionRouteProps {
  permission?: string;
  permissions?: string[];
  mode?: "all" | "any";
  feature?: AccessId;
}

export default function ProtectedPermissionRoute({
  permission,
  permissions = [],
  mode = "all",
  feature,
}: ProtectedPermissionRouteProps) {
  const { activeCompany } = useAuth();

  const {
    loading,
    error,
    hasAnyPermission,
    hasAllPermissions,
    hasPermission,
    refreshPermissions,
  } = usePermissions();

  if (!activeCompany) {
    return <Navigate to="/companies" replace />;
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading permissions...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page-loading">
        <p>{error}</p>
        <button
          type="button"
          onClick={() => {
            void refreshPermissions().catch(() => undefined);
          }}
        >
          Retry
        </button>
      </div>
    );
  }

  const requiredPermissions = permission
    ? [permission, ...permissions]
    : permissions;

  if (requiredPermissions.length === 0 && !feature) {
    return (
      <div className="page-loading">
        <p>Route configuration error: no required permission specified.</p>
      </div>
    );
  }

  const allowed = feature ? hasRequiredPermissions(accessRule(feature), hasPermission) :
    mode === "any"
      ? hasAnyPermission(requiredPermissions)
      : hasAllPermissions(requiredPermissions);

  if (!allowed) {
    return (
      <div className="page-loading">
        <h2>Access denied</h2>
        <p>You do not have permission to access this page.</p>
        <Link to="/companies">Return to workspaces</Link>
      </div>
    );
  }

  return <Outlet />;
}
