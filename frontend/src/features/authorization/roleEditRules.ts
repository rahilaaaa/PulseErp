// Role editing rules for the UI. They mirror the backend in apps/authorization/services/roles.py:
// * is_protected roles: no rename, no permission changes, no membership changes, no deletion.
// * Other roles, including non-protected system roles: rename and permission edits follow the
//   caller's permissions.
// * Any system role (protected or not) cannot be deleted.
// The backend is the authority; this only decides what is shown and enabled.

export interface RoleEditTarget {
  is_system: boolean;
  is_protected: boolean;
}

export interface RoleEditCapabilities {
  canUpdate: boolean;
  canEditPermissions: boolean;
  canDelete: boolean;
  canManageRoleMembers: boolean;
}

export interface RoleEditControls {
  canRename: boolean;
  canEditPermissions: boolean;
  canDelete: boolean;
  canManageRoleMembers: boolean;
}

export function roleEditControls(role: RoleEditTarget, capabilities: RoleEditCapabilities): RoleEditControls {
  const editable = !role.is_protected;

  return {
    canRename: capabilities.canUpdate && editable,
    canEditPermissions: capabilities.canEditPermissions && editable,
    canManageRoleMembers: capabilities.canManageRoleMembers && editable,
    canDelete: capabilities.canDelete && !role.is_system && !role.is_protected,
  };
}
