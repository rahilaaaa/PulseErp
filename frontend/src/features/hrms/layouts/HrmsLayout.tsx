import { useEffect, useState } from "react";
import { Link, Outlet } from "react-router-dom";
import { getAvailableModules } from "../../modules/api";
import { useAuth } from "../../auth/AuthContext";
import { usePermissions } from "../../authorization/PermissionContext";
import { isHrmsAvailable } from "../navigation";
import { HrmsFeedback } from "../components/HrmsUi";

export default function HrmsLayout() {
  const { activeCompany } = useAuth();
  const { permissions, loading: permissionsLoading, error: permissionsError } = usePermissions();
  const companyId = activeCompany?.id;
  // Any change in company or effective grants remounts HRMS pages so no view keeps data it may no longer be allowed to show.
  const pageKey = `${companyId ?? "none"}:${[...permissions].sort().join("|")}`;
  const [access, setAccess] = useState<{ companyId: number | undefined; allowed: boolean; error: boolean } | null>(null);

  useEffect(() => {
    let cancelled = false;
    let revision = 0;
    const load = async () => {
      const current = ++revision;
      setAccess(null);
      try {
        const modules = await getAvailableModules();
        if (!cancelled && revision === current) setAccess({ companyId, error: false, allowed: modules.some(isHrmsAvailable) });
      } catch {
        if (!cancelled && revision === current) setAccess({ companyId, allowed: false, error: true });
      }
    };
    void load();
    window.addEventListener("company-modules-updated", load);
    return () => { cancelled = true; window.removeEventListener("company-modules-updated", load); };
  }, [companyId]);

  if (!access || access.companyId !== companyId || permissionsLoading) {
    return <section className="hrms-page"><HrmsFeedback kind="loading">Loading HRMS workspace…</HrmsFeedback></section>;
  }
  if (!access.allowed || permissionsError) {
    return <section className="hrms-page">
      <h1>HRMS</h1>
      <HrmsFeedback kind="error">
        {access.error || permissionsError
          ? "Unable to verify HRMS access. Reload to try again."
          : "HRMS is unavailable for this workspace. Check installation, enablement, and subscription access."}
      </HrmsFeedback>
      <div><Link to="/modules">View modules</Link></div>
    </section>;
  }

  return <Outlet key={pageKey} />;
}
