import type { Permission } from "./types";

function formatKey(key: string) {
  return key.split(/[_-]/g).map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join(" ");
}

function sectionLabel(permission: Permission) {
  if (permission.module_key === "core") return "System";
  if (permission.module_key === "hrms") return "HRMS";
  if (permission.category === permission.module_key && permission.category_label) {
    return permission.category_label;
  }
  return formatKey(permission.module_key);
}

interface PermissionSection {
  key: string;
  label: string;
  items: Permission[];
}

export function getPermissionSections(permissions: Permission[], search: string) {
  const query = search.trim().toLowerCase();
  const sections = new Map<string, PermissionSection>();

  for (const permission of permissions) {
    const moduleKey = permission.module_key;
    const label = sectionLabel(permission);
    const categoryKey = permission.category || "other";
    const categoryLabel = permission.category_label || formatKey(categoryKey);
    if (query && ![label, categoryLabel, moduleKey, permission.name, permission.description, permission.codename]
      .some((value) => value.toLowerCase().includes(query))) continue;

    let section = sections.get(moduleKey);
    if (!section) {
      section = { key: moduleKey, label, items: [] };
      sections.set(moduleKey, section);
    }
    section.items.push(permission);
  }

  return [...sections.values()];
}
