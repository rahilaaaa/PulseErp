import { Link, Outlet } from "react-router-dom";
import { useCatalog } from "../../modules/useCatalog";
import { useAuth } from "../../auth/useAuth";
import { usePermissions } from "../../authorization/usePermissions";
import { isHrmsAvailable } from "../navigation";
import { HrmsFeedback } from "../components/HrmsUi";

export default function HrmsLayout() {
  const { activeCompany } = useAuth();
  const { permissions, loading: permissionsLoading, error: permissionsError } = usePermissions();
  const companyId = activeCompany?.id;
  // Any change in company or effective grants remounts HRMS pages so no view keeps data it may no longer be allowed to show.
  const pageKey = `${companyId ?? "none"}:${[...permissions].sort().join("|")}`;
  const { modules, loading, error } = useCatalog();

  if (loading || permissionsLoading) {
    return <section className="hrms-page"><HrmsFeedback kind="loading">Loading HRMS workspace…</HrmsFeedback></section>;
  }
  if (!modules.some(isHrmsAvailable) || permissionsError) {
    return <section className="hrms-page">
      <h1>HRMS</h1>
      <HrmsFeedback kind="error">
        {error || permissionsError
          ? "Unable to verify HRMS access. Reload to try again."
          : "HRMS is unavailable for this workspace. Check installation, enablement, and subscription access."}
      </HrmsFeedback>
      <div><Link to="/modules">View modules</Link></div>
    </section>;
  }

  return <Outlet key={pageKey} />;
}
