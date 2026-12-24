import { useCallback, useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { checkPlatformAdminAccess } from "../../features/platform-admin/api";

type AccessState = "checking" | "allowed" | "denied" | "error";

export default function ProtectedPlatformAdminRoute() {
  const { loading, isAuthenticated } = useAuth();

  const [accessState, setAccessState] = useState<AccessState>("checking");

  const verifyAccess = useCallback(async () => {
    setAccessState("checking");

    try {
      const response = await checkPlatformAdminAccess();

      setAccessState(
        response.is_platform_admin ? "allowed" : "denied",
      );
    } catch {
      setAccessState("error");
    }
  }, []);

  useEffect(() => {
    if (!loading && isAuthenticated) {
      void verifyAccess();
    }
  }, [loading, isAuthenticated, verifyAccess]);

  if (loading || accessState === "checking") {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Verifying Platform Admin access...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (accessState === "denied") {
    return <Navigate to="/companies" replace />;
  }

  if (accessState === "error") {
    return (
      <div className="page-loading">
        <p>Unable to verify Platform Admin access.</p>
        <button
          type="button"
          className="management-secondary-button"
          onClick={() => void verifyAccess()}
        >
          Try again
        </button>
      </div>
    );
  }

  return <Outlet />;
}