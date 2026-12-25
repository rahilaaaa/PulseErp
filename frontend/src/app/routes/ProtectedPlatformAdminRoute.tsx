import { useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../features/auth/useAuth";
import { checkPlatformAdminAccess } from "../../features/platform-admin/api";

type AccessState = "checking" | "allowed" | "denied" | "error";

export default function ProtectedPlatformAdminRoute() {
  const { loading, isAuthenticated, user } = useAuth();
  if (loading) return <AccessLoading />;
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  return <PlatformAdminAccess key={user?.id} />;
}

function AccessLoading() {
  return (
    <div className="page-loading">
      <div className="spinner" />
      <p>Verifying Platform Admin access...</p>
    </div>
  );
}

function PlatformAdminAccess() {
  const [accessState, setAccessState] = useState<AccessState>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void checkPlatformAdminAccess()
      .then((response) => {
        if (active) setAccessState(response.is_platform_admin ? "allowed" : "denied");
      })
      .catch(() => { if (active) setAccessState("error"); });
    return () => { active = false; };
  }, [attempt]);

  if (accessState === "checking") return <AccessLoading />;
  if (accessState === "denied") return <Navigate to="/companies" replace />;
  if (accessState === "error") {
    return (
      <div className="page-loading">
        <p>Unable to verify Platform Admin access.</p>
        <button
          type="button"
          className="management-secondary-button"
          onClick={() => {
            setAccessState("checking");
            setAttempt((value) => value + 1);
          }}
        >
          Try again
        </button>
      </div>
    );
  }

  return <Outlet />;
}
