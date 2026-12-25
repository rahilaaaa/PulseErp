import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../features/auth/useAuth";
import { useCatalog } from "../../features/modules/useCatalog";
import { isProjectManagementAvailable } from "../../features/project-management/navigation";

export default function ProtectedProjectManagementRoute() {
  const { activeCompany } = useAuth();
  const { modules, loading, error } = useCatalog();

  if (!activeCompany) return <Navigate to="/companies" replace />;
  if (loading) {
    return <div className="page-loading"><div className="spinner" /><p>Checking module access…</p></div>;
  }
  if (error || !modules.some(isProjectManagementAvailable)) return <Navigate to="/modules" replace />;
  return <Outlet />;
}
