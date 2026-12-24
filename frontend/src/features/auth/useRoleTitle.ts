import { useEffect, useState } from "react";

import { useAuth } from "./AuthContext";
import { usePermissions } from "../authorization/PermissionContext";
import { getMyEmployee } from "../hrms/api";

const ROLE_LABELS: Record<string, string> = {
  owner: "Company Owner",
  admin: "Company Admin",
  member: "Member",
};

// The company role, e.g. "Company Admin".
export function useRoleName() {
  const { activeCompany } = useAuth();
  return activeCompany?.role ? ROLE_LABELS[activeCompany.role] || "Member" : "Company Member";
}

// The HRMS designation when the user can see their own employee record; otherwise the company role.
export function useRoleTitle() {
  const { activeCompany } = useAuth();
  const { hasPermission } = usePermissions();
  const roleName = useRoleName();
  const canViewOwnEmployee = hasPermission("hrms.employee.view_own") || hasPermission("hrms.employee.view");
  const [designation, setDesignation] = useState<{ companyId: number; name: string } | null>(null);

  useEffect(() => {
    const companyId = activeCompany?.id;
    if (!companyId || !canViewOwnEmployee) return;
    let current = true;
    getMyEmployee()
      .then((employee) => { if (current) setDesignation({ companyId, name: employee.designation_name ?? "" }); })
      .catch(() => { if (current) setDesignation(null); });
    return () => { current = false; };
  }, [activeCompany?.id, canViewOwnEmployee]);

  return (canViewOwnEmployee && designation?.companyId === activeCompany?.id && designation?.name) || roleName;
}
