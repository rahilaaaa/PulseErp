import { useEffect, useState } from "react";
import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../../features/auth/AuthContext";
import { getAvailableModules } from "../../features/modules/api";
import { isProjectManagementAvailable } from "../../features/project-management/navigation";

export default function ProtectedProjectManagementRoute() {
  const { activeCompany } = useAuth();
  const [state, setState] = useState<{ companyId: number | null; loading: boolean; allowed: boolean }>({
    companyId: null, loading: true, allowed: false,
  });

  useEffect(() => {
    let current = true;
    const companyId = activeCompany?.id ?? null;
    if (companyId === null) {
      return () => { current = false; };
    }
    let revision = 0;
    const load = () => {
      const request = ++revision;
      setState({ companyId, loading: true, allowed: false });
      getAvailableModules().then((modules) => {
        if (current && request === revision) setState({ companyId, loading: false, allowed: modules.some(isProjectManagementAvailable) });
      }).catch(() => {
        if (current && request === revision) setState({ companyId, loading: false, allowed: false });
      });
    };
    load();
    window.addEventListener("company-modules-updated", load);
    return () => { current = false; window.removeEventListener("company-modules-updated", load); };
  }, [activeCompany?.id]);

  if (!activeCompany) return <Navigate to="/companies" replace />;
  if (state.companyId !== activeCompany.id || state.loading) {
    return <div className="page-loading"><div className="spinner" /><p>Checking module access…</p></div>;
  }
  if (!state.allowed) return <Navigate to="/modules" replace />;
  return <Outlet />;
}
