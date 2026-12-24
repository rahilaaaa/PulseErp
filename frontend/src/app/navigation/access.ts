import type { AvailableModule } from "../../features/modules/types";

export type NavigationPlacement = "main" | "hrms" | "project" | "hidden";
export interface AccessDescriptor {
  id: string;
  label: string;
  path: string;
  module?: "hrms" | "project_management";
  permissions: readonly string[];
  mode?: "all" | "any";
  anyOf?: readonly string[];
  placement: NavigationPlacement;
  icon?: string;
  end?: boolean;
  workspace?: "active";
  // Navigation only: hide the entry when any of these grants is held (the route stays reachable).
  navigationHiddenWhen?: readonly string[];
}

export const accessDescriptors = [
  { id: "overview", label: "Overview", path: "/dashboard", permissions: [], placement: "main", workspace: "active", end: true },
  { id: "modules", label: "Modules", path: "/modules", permissions: ["modules.view"], placement: "main" },
  { id: "roles", label: "Roles & Permissions", path: "/roles", permissions: ["roles.view"], placement: "main" },
  { id: "users", label: "Users", path: "/users", permissions: ["users.view"], placement: "main" },
  { id: "company-details", label: "Company Details", path: "/company-details", permissions: ["company.settings.view"], placement: "main", workspace: "active" },
  { id: "billing", label: "Billing", path: "/billing", permissions: ["billing.view", "billing.manage"], mode: "any", placement: "main", workspace: "active" },
  { id: "my-attendance", label: "My Attendance", path: "/hrms/attendance", module: "hrms", permissions: ["hrms.attendance.view_own", "hrms.attendance.view", "hrms.attendance.check_in", "hrms.attendance.check_out"], mode: "any", placement: "main", end: true, icon: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM12 6v6l4 2" },
  { id: "my-leave", label: "My Leave", path: "/hrms/leave", module: "hrms", permissions: ["hrms.leave.view_own", "hrms.leave.view"], mode: "any", placement: "main", end: true, icon: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18m-12 5h6" },
  { id: "request-leave", label: "Request Leave", path: "/hrms/leave/request", module: "hrms", permissions: ["hrms.leave.request"], placement: "main", end: true, navigationHiddenWhen: ["hrms.leave.view_own", "hrms.leave.view"], icon: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18m-9 4v4m-2-2h4" },
  { id: "holidays", label: "Holidays", path: "/hrms/holidays", module: "hrms", permissions: ["hrms.holiday.view"], placement: "main", icon: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18m-13 4h2m4 0h2" },
  { id: "my-tasks", label: "My Tasks", path: "/projects/my-tasks", module: "project_management", permissions: ["project_management.tasks.view_own"], placement: "main", icon: "M5 5h14M5 12h14M5 19h9M3 5l1 1 2-2M3 12l1 1 2-2M3 19l1 1 2-2" },
  { id: "my-profile", label: "My Profile", path: "/profile", permissions: [], placement: "hidden", workspace: "active" },
  { id: "hrms-overview", label: "HRMS Overview", path: "/hrms", module: "hrms", permissions: [], placement: "hidden", workspace: "active" },
  { id: "employees", label: "Employees & Organization", path: "/hrms/employees", module: "hrms", permissions: ["hrms.employee.view_team", "hrms.employee.view_all", "hrms.employee.view", "hrms.employee.manage"], mode: "any", placement: "hrms", icon: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-4M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0zm4-4a4 4 0 0 1 0 8" },
  { id: "attendance-management", label: "Attendance Management", path: "/hrms/attendance/manage", module: "hrms", permissions: ["hrms.attendance.view_team", "hrms.attendance.view_all", "hrms.attendance.view"], mode: "any", placement: "hrms", icon: "M4 3h16v18H4zM8 8h8m-8 4h8m-8 4h4" },
  { id: "leave-management", label: "Leave & Holidays", path: "/hrms/leave/manage", module: "hrms", permissions: ["hrms.leave.view_team", "hrms.leave.view_all", "hrms.leave.view"], mode: "any", placement: "hrms", icon: "M3 5h18v16H3zM7 3v4m10-4v4M3 10h18m-13 4h2m4 0h2" },
  { id: "leave-approvals", label: "Leave Approvals", path: "/hrms/leave/approvals", module: "hrms", permissions: ["hrms.leave.decide"], placement: "hrms", icon: "M9 5H5v16h14V5h-4M9 3h6v4H9zm0 11 2 2 4-4" },
  { id: "project-overview", label: "Project Overview", path: "/projects/overview", module: "project_management", permissions: ["project_management.overview.view"], placement: "project", icon: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z" },
  { id: "projects", label: "Projects", path: "/projects/list", module: "project_management", permissions: ["project_management.projects.view_own", "project_management.projects.view_all"], mode: "any", placement: "project", icon: "M3 5h18v15H3zM7 9h10M7 13h7M8 3v4m8-4v4" },
  { id: "my-projects", label: "My Projects", path: "/projects/my-projects", module: "project_management", permissions: ["project_management.projects.view_own"], placement: "project", icon: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-8 9a8 8 0 0 1 16 0" },
  { id: "task-reviews", label: "Task Reviews", path: "/projects/task-reviews", module: "project_management", permissions: ["project_management.submissions.review", "project_management.submissions.view_project", "project_management.submissions.view_all"], mode: "any", placement: "project", icon: "M9 11l3 3 8-8M4 4h10v16H4z" },
  { id: "calendar", label: "Calendar", path: "/projects/calendar", module: "project_management", permissions: ["project_management.calendar.view"], placement: "project", icon: "M5 5h14v16H5zM5 10h14M9 3v4m6-4v4" },
  { id: "reports", label: "Reports", path: "/projects/reports", module: "project_management", permissions: ["project_management.reports.view"], placement: "project", icon: "M4 20V4m0 16h16M8 16v-4m4 4V8m4 8v-6" },
  { id: "task-board", label: "Task Board", path: "/projects/task-board", module: "project_management", permissions: ["project_management.board.view"], anyOf: ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"], placement: "project", icon: "M3 4h5v16H3zm7 0h5v10h-5zm7 0h4v13h-4z" },
  { id: "submission-policies", label: "Submission Policies", path: "/projects/settings/submission-policies", module: "project_management", permissions: ["project_management.policies.view"], placement: "project", icon: "M4 4h16v16H4zM8 8h8M8 12h8M8 16h5" },
] as const satisfies readonly AccessDescriptor[];

export type AccessId = (typeof accessDescriptors)[number]["id"];
export function accessRule(id: AccessId): AccessDescriptor {
  return accessDescriptors.find((entry) => entry.id === id)!;
}

export function hasAccess(rule: AccessDescriptor, hasPermission: (permission: string) => boolean, modules: readonly AvailableModule[], activeWorkspace: boolean): boolean {
  if (rule.workspace === "active" && !activeWorkspace) return false;
  if (rule.navigationHiddenWhen?.some(hasPermission)) return false;
  if (rule.module && !modules.some((module) => module.key === rule.module && module.installation_status === "installed" && module.is_enabled && module.can_access && module.status === "available")) return false;
  return hasRequiredPermissions(rule, hasPermission);
}

export function hasRequiredPermissions(rule: AccessDescriptor, hasPermission: (permission: string) => boolean): boolean {
  const primary = rule.mode === "any" ? rule.permissions.some(hasPermission) : rule.permissions.every(hasPermission);
  return primary && (!rule.anyOf || rule.anyOf.some(hasPermission));
}
