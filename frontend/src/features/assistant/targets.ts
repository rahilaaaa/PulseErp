// The server names a page or a record; only this file turns that into a link.
import { accessDescriptors, hasAccess, type AccessDescriptor } from "../../app/navigation/access.ts";
import type { AvailableModule } from "../modules/types";
import type { Target } from "./types";

type HasPermission = (permission: string) => boolean;

const rules: readonly AccessDescriptor[] = accessDescriptors;

/** A page this person may open, or null. */
export function pageLink(id: string | undefined, hasPermission: HasPermission, modules: readonly AvailableModule[]) {
  const rule = rules.find((entry) => entry.id === id);
  // navigationHiddenWhen only tidies the menu; the page itself stays reachable.
  if (!rule || !hasAccess({ ...rule, navigationHiddenWhen: undefined }, hasPermission, modules, true)) return null;
  return { label: rule.label, path: rule.path };
}

const records: Record<string, { path: string; rule: AccessDescriptor }> = {
  task: { path: "/projects/tasks/", rule: {
    id: "task", label: "Task", path: "", placement: "hidden", module: "project_management", mode: "any",
    permissions: ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"],
  } },
  project: { path: "/projects/list/", rule: rules.find((entry) => entry.id === "projects")! },
  employee: { path: "/hrms/employees/", rule: rules.find((entry) => entry.id === "employees")! },
};

/** The path of a record page this person may open, or null. The page checks the record itself. */
export function targetPath(target: Target | undefined, hasPermission: HasPermission, modules: readonly AvailableModule[]) {
  if (!target || !Object.hasOwn(records, target.type)) return null;
  const { path, rule } = records[target.type];
  return hasAccess(rule, hasPermission, modules, true) ? path + encodeURIComponent(target.id) : null;
}

/** What to tell the person when a question fails. */
export function failureText(status: number | undefined) {
  if (status === undefined) return "Pulse can’t be reached. Check your connection and try again.";
  if (status === 403) return "The assistant isn’t available with your current access.";
  if (status === 409) return "This conversation expired, so a new one was started. Please ask again.";
  if (status === 429) return "You have asked many questions in a short time. Try again in a minute.";
  if (status === 503) return "I can’t understand free-text questions right now. Suggested questions still work.";
  return "Something went wrong. Please try again.";
}
