import { sharePending } from "../../shared/api/pendingRequest";
import { useEffect, useState } from "react";

import { useAuth } from "./useAuth";
import { usePermissions } from "../authorization/usePermissions";
import { getMyEmployee } from "../hrms/api";

const employeeRequests = new Map<string, ReturnType<typeof getMyEmployee>>();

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
export function useRoleTitle(enabled = true) {
  const { user, activeCompany } = useAuth();
  const { hasPermission } = usePermissions();
  const roleName = useRoleName();
  const canViewOwnEmployee = hasPermission("hrms.employee.view_own") || hasPermission("hrms.employee.view");
  const [designation, setDesignation] = useState<{ companyId: number; name: string } | null>(null);

  useEffect(() => {
    const companyId = activeCompany?.id;
    if (!enabled || !companyId || !canViewOwnEmployee) return;
    let current = true;
    sharePending(employeeRequests, JSON.stringify([user?.id, companyId]), getMyEmployee)
      .then((employee) => { if (current) setDesignation({ companyId, name: employee.designation_name ?? "" }); })
      .catch(() => { if (current) setDesignation(null); });
    return () => { current = false; };
  }, [activeCompany?.id, canViewOwnEmployee, enabled, user?.id]);

  return (canViewOwnEmployee && designation?.companyId === activeCompany?.id && designation?.name) || roleName;
}
