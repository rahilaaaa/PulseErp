
import type { ReactNode } from "react";
import { usePermissions } from "../PermissionContext";

interface PermissionGateProps {
  permission?: string;
  permissions?: string[];
  mode?: "all" | "any";
  fallback?: ReactNode;
  children: ReactNode;
}

export default function PermissionGate({
  permission,
  permissions = [],
  mode = "all",
  fallback = null,
  children,
}: PermissionGateProps) {
  const {
    loading,
    hasPermission,
    hasAnyPermission,
    hasAllPermissions,
  } = usePermissions();

  if (loading) {
    return null;
  }

  const requiredPermissions = permission
    ? [permission, ...permissions]
    : permissions;

  // An empty permission list must not grant access accidentally.
  if (requiredPermissions.length === 0) {
    return fallback;
  }

  const allowed =
    mode === "any"
      ? hasAnyPermission(requiredPermissions)
      : hasAllPermissions(requiredPermissions);

  // Keep the single-permission helper available for simple checks.
  if (permission && permissions.length === 0 && !hasPermission(permission)) {
    return fallback;
  }

  return allowed ? children : fallback;
}
