import { useEffect, useState } from "react";
import { Link, Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../../features/auth/useAuth";
import { usePermissions } from "../../features/authorization/usePermissions";
import { getOnboardingStatus } from "../../features/companies/api";
import { routeForOnboardingStep } from "../../features/companies/onboardingRoute";

export default function ProtectedWorkspaceRoute() {
  const { activeCompany, onboardingStatus } = useAuth();
  const { loading, error, refreshPermissions } = usePermissions();
  const companyId = activeCompany?.id;
  const [onboarding, setOnboarding] = useState<{
    companyId: number;
    step: string | null;
    error: boolean;
  } | null>(null);

  useEffect(() => {
    if (!companyId || loading || error || onboardingStatus?.company?.id === companyId) return;
    let cancelled = false;
    void getOnboardingStatus().then((response) => {
      if (!cancelled) {
        if (response.company && response.company.id !== companyId) throw new Error("Company changed");
        setOnboarding({ companyId, step: response.step, error: false });
      }
    }).catch(() => {
      if (!cancelled) setOnboarding({ companyId, step: null, error: true });
    });
    return () => { cancelled = true; };
  }, [companyId, loading, error, onboardingStatus]);

  if (!activeCompany) return <Navigate to="/companies" replace />;
  if (loading) return <div className="page-loading"><div className="spinner" /><p>Loading workspace…</p></div>;
  if (error) return <div className="page-loading"><p>Unable to verify workspace access.</p><button type="button" onClick={() => void refreshPermissions().catch(() => undefined)}>Retry</button><Link to="/companies">Choose a workspace</Link></div>;
  const current = onboardingStatus && onboardingStatus.company?.id === companyId ? { companyId, step: onboardingStatus.step, error: false } : onboarding;
  if (!current || current.companyId !== companyId) return <div className="page-loading"><div className="spinner" /><p>Checking workspace setup…</p></div>;
  if (current.error) return <div className="page-loading"><p>Unable to verify workspace setup.</p><Link to="/companies">Choose a workspace</Link></div>;
  if (current.step !== "dashboard") return <Navigate to={routeForOnboardingStep(current.step ?? "")} replace />;
  return <Outlet />;
}
