import PaginatedRows from "../../../shared/components/PaginatedRows";
import ConfirmDialog from "../../../shared/components/ConfirmDialog";
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";

import {
  createCompanyRole,
  deleteCompanyRole,
  getAvailablePermissions,
  getCompanyRoles,
  replaceRolePermissions,
  updateCompanyRole,
} from "../api";
import { getCompanyMembers, updateCompanyMember } from "../../members/api/memberships";
import { usePermissions } from "../usePermissions";
import { roleEditControls } from "../roleEditRules";
import { getPermissionSections } from "../permissionSections";
import { getPermissionSections } from "../permissionSections";
import type { CompanyRole, Permission } from "../types";
import type { CompanyMember } from "../../members/types/memberships";

import "./RolesPage.css";

type RoleTab = "permissions" | "members" | "description";

function getErrorMessage(error: unknown): string {
  if (typeof error === "object" && error !== null && "response" in error) {
    const data = (error as { response?: { data?: unknown } }).response?.data;

    if (typeof data === "string" && data.trim()) return data.trim();

    if (typeof data === "object" && data !== null) {
      const record = data as Record<string, unknown>;
      for (const key of ["detail", "message", "error", "name"]) {
        const value = record[key];
        if (typeof value === "string" && value.trim()) return value.trim();
        if (Array.isArray(value) && value.length) return String(value[0]);
      }
      for (const value of Object.values(record)) {
        if (typeof value === "string" && value.trim()) return value.trim();
        if (Array.isArray(value) && value.length) return String(value[0]);
      }
    }
  }

  return error instanceof Error && error.message
    ? error.message
    : "Something went wrong. Please try again.";
}


const preferredActionOrder = ["view", "create", "update", "delete", "approve", "assign", "manage"];
const preferredScopeOrder = ["none", "own", "team", "project", "assigned", "company", "legacy"];

function getPermissionMatrix(
  permissions: Permission[],
  categoryKey: string,
) {
  const resources = new Map<string, { label: string; permissions: Map<string, Permission[]> }>();
  const actions = new Map<string, { label: string; action: string; scope: string }>();

  for (const permission of permissions) {
    const meta = permission.presentation;
    const resourceKey = meta.resource_key || categoryKey;
    const actionKey = `${meta.action_key}:${meta.scope}`;
    const resource = resources.get(resourceKey) ?? {
      label: meta.resource_label,
      permissions: new Map<string, Permission[]>(),
    };

    resource.permissions.set(actionKey, [...(resource.permissions.get(actionKey) ?? []), permission]);
    resources.set(resourceKey, resource);
    actions.set(actionKey, { label: meta.action_label, action: meta.action_key, scope: meta.scope });
  }

  const actionKeys = [...actions.keys()].sort((left, right) => {
    const leftMeta = actions.get(left)!;
    const rightMeta = actions.get(right)!;
    const actionRank = (key: string) => { const index = preferredActionOrder.indexOf(key); return index < 0 ? preferredActionOrder.length : index; };
    const scopeRank = (key: string) => { const index = preferredScopeOrder.indexOf(key); return index < 0 ? preferredScopeOrder.length : index; };
    return actionRank(leftMeta.action) - actionRank(rightMeta.action) ||
      scopeRank(leftMeta.scope) - scopeRank(rightMeta.scope) ||
      leftMeta.label.localeCompare(rightMeta.label);
  });

  return {
    actions: actionKeys.map((key) => ({ key, label: actions.get(key)!.label })),
    resources: [...resources.entries()].map(([key, value]) => ({ key, ...value })),
  };
}

function PermissionMatrix({ items, groupKey, label, selectedPermissionIds, disabled, onToggle }: {
  items: Permission[];
  groupKey: string;
  label: string;
  selectedPermissionIds: number[];
  disabled: boolean;
  onToggle: (id: number) => void;
}) {
  const matrix = useMemo(() => getPermissionMatrix(items, groupKey), [items, groupKey]);
  return (
    <div className="roles-matrix-scroll" role="region" aria-label={label + " permission matrix"} tabIndex={0}>
      <table className="roles-permission-matrix">
        <thead><tr>
          <th scope="col" className="roles-matrix-resource">Resource</th>
          {matrix.actions.map((action) => <th scope="col" key={action.key}>{action.label}</th>)}
        </tr></thead>
        <PaginatedRows><tbody>{matrix.resources.map((resource) => (
          <tr key={resource.key}>
            <th scope="row" className="roles-matrix-resource">{resource.label}</th>
            {matrix.actions.map((action) => {
              const cellPermissions = resource.permissions.get(action.key);
              return cellPermissions ? (
                <td key={action.key}>
                  {cellPermissions.map((permission) => <label key={permission.id} className="roles-matrix-option" title={[permission.description || permission.name, permission.presentation.scope_note].filter(Boolean).join(" ")}>
                    <input type="checkbox"
                      checked={selectedPermissionIds.includes(permission.id)}
                      disabled={disabled}
                      onChange={() => onToggle(permission.id)}
                      aria-label={permission.name + " (" + permission.codename + ")"} />
                    {cellPermissions.length > 1 && <span>{permission.name}</span>}
                  </label>)}
                </td>
              ) : <td key={action.key} className="roles-matrix-unsupported" aria-label="Not available">—</td>;
            })}
          </tr>
        ))}</tbody></PaginatedRows>
      </table>
    </div>
  );
}

function memberName(member: CompanyMember): string {
  return [member.first_name, member.last_name].filter(Boolean).join(" ") || member.email;
}

function initials(value: string): string {
  return value
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export default function RolesPage() {
  const { hasPermission, refreshPermissions } = usePermissions();

  const canViewRoles = hasPermission("roles.view");
  const canCreate = hasPermission("roles.create");
  const canUpdate = hasPermission("roles.update");
  const canDelete = hasPermission("roles.delete");
  const canViewPermissions = hasPermission("roles.permissions.view");
  const canUpdatePermissions = hasPermission("roles.permissions.update");
  const canAssignRoles = hasPermission("roles.assign");
  const canViewUsers = hasPermission("users.view");

  const canEditPermissions = canViewPermissions && canUpdatePermissions;
  const canManageRoleMembers = canViewUsers && canAssignRoles;


  const [roles, setRoles] = useState<CompanyRole[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [members, setMembers] = useState<CompanyMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null);
  const [view, setView] = useState<"overview" | "details">("overview");
  const [activeTab, setActiveTab] = useState<RoleTab>("permissions");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [editingRole, setEditingRole] = useState(false);
  const [roleName, setRoleName] = useState("");
  const [roleDescription, setRoleDescription] = useState("");
  const [selectedPermissionIds, setSelectedPermissionIds] = useState<number[]>([]);
  const [permissionSearch, setPermissionSearch] = useState("");
  const [memberSearch, setMemberSearch] = useState("");
  const [memberToAdd, setMemberToAdd] = useState<number | null>(null);
  const [roleToDelete, setRoleToDelete] = useState<CompanyRole | null>(null);

  const loadData = useCallback((isCurrent: () => boolean = () => true) => {
    return Promise.all([
        getCompanyRoles(),
        canViewPermissions ? getAvailablePermissions() : Promise.resolve([] as Permission[]),
        canViewUsers ? getCompanyMembers() : Promise.resolve([] as CompanyMember[]),
      ])
      .then(([roleData, permissionData, memberData]) => {
        if (!isCurrent()) return;
        setError("");
        setRoles(roleData);
        setPermissions(permissionData);
        setMembers(memberData);
        setSelectedRoleId((current) =>
          current && roleData.some((role) => role.id === current)
            ? current
            : roleData[0]?.id ?? null,
        );
      }).catch((loadError) => {
        if (!isCurrent()) return;
        setError(getErrorMessage(loadError));
      }).finally(() => {
        if (!isCurrent()) return;
        setLoading(false);
      });
  }, [canViewPermissions, canViewUsers]);

  useEffect(() => {
    let active = true;
    if (canViewRoles) void loadData(() => active);
    return () => { active = false; };
  }, [canViewRoles, loadData]);

  const selectedRole = useMemo(
    () => roles.find((role) => role.id === selectedRoleId) ?? null,
    [roles, selectedRoleId],
  );
  const visiblePermissionIds = useMemo(() => new Set(permissions.map((permission) => permission.id)), [permissions]);
  const selectedVisibleCount = selectedPermissionIds.filter((id) => visiblePermissionIds.has(id)).length;

  const [draftRole, setDraftRole] = useState(selectedRole);
  if (draftRole !== selectedRole) {
    setDraftRole(selectedRole);
    if (!selectedRole) {
      setSelectedPermissionIds([]);
      setRoleName("");
      setRoleDescription("");
      setEditingRole(false);
    } else {
      setSelectedPermissionIds(selectedRole.permissions.map((permission) => permission.id));
      setRoleName(selectedRole.name);
      setRoleDescription(selectedRole.description ?? "");
      setEditingRole(false);
      setActiveTab("permissions");
    }
  }

  const permissionSections = useMemo(
    () => getPermissionSections(permissions, permissionSearch),
    [permissions, permissionSearch],
  );

  const assignedMembers = useMemo(() => {
    if (!selectedRole) return [];
    return members.filter(
      (member) =>
        member.status === "active" &&
        member.assigned_roles.some((role) => role.id === selectedRole.id),
    );
  }, [members, selectedRole]);

  const availableMembers = useMemo(() => {
    const query = memberSearch.trim().toLowerCase();
    return members.filter((member) => {
      if (member.status !== "active") return false;
      if (member.assigned_roles.some((assignedRole) =>
        roles.some((role) => role.id === assignedRole.id && role.is_protected),
      )) return false;
      if (member.assigned_roles.some((role) => role.id === selectedRole?.id)) return false;
      const searchable = `${member.first_name} ${member.last_name} ${member.email}`.toLowerCase();
      return !query || searchable.includes(query);
    });
  }, [members, memberSearch, selectedRole, roles]);

  const roleUserCount = (roleId: number) =>
    members.filter(
      (member) =>
        member.status === "active" &&
        member.assigned_roles.some((role) => role.id === roleId),
    ).length;

  const openRole = (role: CompanyRole) => {
    setSelectedRoleId(role.id);
    setView("details");
    setActiveTab("permissions");
    setError("");
    setSuccess("");
    setShowCreateForm(false);
  };

  const handleCreateRole = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canCreate || !roleName.trim()) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await createCompanyRole({
        name: roleName.trim(),
        description: roleDescription.trim(),
      });
      const updatedRoles = await getCompanyRoles();
      setRoles(updatedRoles);
      const created = updatedRoles.find((role) => role.name === roleName.trim());
      setSelectedRoleId(created?.id ?? updatedRoles[0]?.id ?? null);
      setShowCreateForm(false);
      setRoleName("");
      setRoleDescription("");
      setSuccess("Role created successfully.");
      if (created) setView("details");
    } catch (createError) {
      setError(getErrorMessage(createError));
    } finally {
      setSaving(false);
    }
  };

  const handleUpdateRole = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedRole || !roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canRename || !roleName.trim()) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updated = await updateCompanyRole(selectedRole.id, {
        name: roleName.trim(),
        description: roleDescription.trim(),
      });
      setRoles((current) => current.map((role) => role.id === updated.id ? updated : role));
      setEditingRole(false);
      setSuccess("Role details updated.");
    } catch (updateError) {
      setError(getErrorMessage(updateError));
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRole = async () => {
    if (!roleToDelete || !roleEditControls(roleToDelete, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canDelete) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await deleteCompanyRole(roleToDelete.id);
      const updatedRoles = roles.filter((role) => role.id !== roleToDelete.id);
      setRoles(updatedRoles);
      setSelectedRoleId(updatedRoles[0]?.id ?? null);
      setRoleToDelete(null);
      setView("overview");
      setSuccess("Role deleted successfully.");
    } catch (deleteError) {
      setError(getErrorMessage(deleteError));
    } finally {
      setSaving(false);
    }
  };

  const togglePermission = (permissionId: number) => {
    if (!selectedRole || !roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canEditPermissions) return;
    setSelectedPermissionIds((current) =>
      current.includes(permissionId)
        ? current.filter((id) => id !== permissionId)
        : [...current, permissionId],
    );
  };

  const handleSavePermissions = async () => {
    if (!selectedRole || !roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canEditPermissions) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updated = await replaceRolePermissions(selectedRole.id, {
        permission_ids: selectedPermissionIds,
      });
      setRoles((current) => current.map((role) => role.id === updated.id ? updated : role));
      setSelectedPermissionIds(updated.permissions.map((permission) => permission.id));
      setSuccess("Permissions saved successfully.");
      await refreshPermissions();
    } catch (saveError) {
      setError(getErrorMessage(saveError));
    } finally {
      setSaving(false);
    }
  };

  const handleAddMember = async () => {
    if (!selectedRole || !memberToAdd || !canManageRoleMembers || selectedRole.is_protected) return;
    const member = members.find((item) => item.id === memberToAdd);
    if (!member) return;
    if (member.assigned_roles.some((assignedRole) =>
      roles.some((role) => role.id === assignedRole.id && role.is_protected),
    )) {
      setError("Members with a protected role cannot be changed here.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const existingRoleIds = member.assigned_roles
        .filter((role) => roles.some((availableRole) => availableRole.id === role.id))
        .map((role) => role.id);

      await updateCompanyMember(member.id, {
        role_ids: [...new Set([...existingRoleIds, selectedRole.id])],
      });
      setMemberToAdd(null);
      setMemberSearch("");
      const updatedMembers = await getCompanyMembers();
      setMembers(updatedMembers);
      setSuccess(`${memberName(member)} assigned to ${selectedRole.name}.`);
    } catch (assignError) {
      setError(getErrorMessage(assignError));
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveMember = async (member: CompanyMember) => {
    if (!selectedRole || !canManageRoleMembers || selectedRole.is_protected) return;
    if (member.assigned_roles.some((role) =>
      roles.some((availableRole) => availableRole.id === role.id && availableRole.is_protected),
    )) {
      setError("This member has a protected role and cannot be changed here.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const remainingRoleIds = member.assigned_roles
        .filter((role) => role.id !== selectedRole.id)
        .filter((role) => roles.some((availableRole) => availableRole.id === role.id))
        .map((role) => role.id);

      await updateCompanyMember(member.id, { role_ids: remainingRoleIds });
      setMembers((current) =>
        current.map((item) =>
          item.id === member.id
            ? {
                ...item,
                assigned_roles: item.assigned_roles.filter((role) => role.id !== selectedRole.id),
              }
            : item,
        ),
      );
      setSuccess(`${memberName(member)} removed from ${selectedRole.name}.`);
    } catch (removeError) {
      setError(getErrorMessage(removeError));
    } finally {
      setSaving(false);
    }
  };

  if (!canViewRoles) {
    return (
      <section className="management-page roles-page">
        <div className="roles-empty-state">
          <h2>Access restricted</h2>
          <p>You do not have permission to view company roles.</p>
        </div>
      </section>
    );
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <span>Loading roles and permissions...</span>
      </div>
    );
  }

  return (
    <section className="management-page roles-page">
      <header className="roles-page-header">
        <div>
          {view === "details" && (
            <button
              type="button"
              className="roles-back-link"
              onClick={() => {
                setView("overview");
                setEditingRole(false);
                setError("");
                setSuccess("");
              }}
            >
              ← Back to roles
            </button>
          )}
          <h1>{view === "overview" ? "Roles & Permissions" : selectedRole?.name ?? "Role details"}</h1>
          {/* <p>
            {view === "overview"
              ? "Manage company roles and control access across your workspace."
              : "Manage role permissions, assigned members and role information."}
          </p> */}
        </div>

        {view === "overview" && canCreate && (
          <button
            type="button"
            className="management-primary-button"
            onClick={() => {
              setRoleName("");
              setRoleDescription("");
              setShowCreateForm((current) => !current);
              setError("");
              setSuccess("");
            }}
          >
            + Create role
          </button>
        )}
      </header>

      {error && <div className="management-alert error" role="alert">{error}</div>}
      {success && <div className="management-alert success" role="status">{success}</div>}

      {showCreateForm && (
        <form className="roles-form-card" onSubmit={handleCreateRole}>
          <div className="roles-section-heading">
            <div>
              <h2>Create custom role</h2>
              <p>Create a role, then configure its permissions and members.</p>
            </div>
          </div>
          <div className="roles-form-grid">
            <label>
              Role name
              <input
                value={roleName}
                onChange={(event) => setRoleName(event.target.value)}
                maxLength={100}
                required
                placeholder="e.g. HR Manager"
              />
            </label>
            <label>
              Description
              <input
                value={roleDescription}
                onChange={(event) => setRoleDescription(event.target.value)}
                maxLength={500}
                placeholder="Describe this role's responsibilities"
              />
            </label>
          </div>
          <div className="roles-form-actions">
            <button type="button" className="management-secondary-button" onClick={() => setShowCreateForm(false)} disabled={saving}>
              Cancel
            </button>
            <button type="submit" className="management-primary-button" disabled={saving || !roleName.trim()}>
              {saving ? "Creating..." : "Create role"}
            </button>
          </div>
        </form>
      )}

      {view === "overview" ? (
        <>
          <div className="roles-overview-summary">
            <div className="roles-summary-item">
              <span className="roles-summary-icon">▦</span>
              <div><strong>{roles.length}</strong><span>Total roles</span></div>
            </div>
            <div className="roles-summary-item">
              <span className="roles-summary-icon">♙</span>
              <div><strong>{canViewUsers ? members.filter((member) => member.status === "active").length : "—"}</strong><span>Active members{!canViewUsers ? " · restricted" : ""}</span></div>
            </div>
            <div className="roles-summary-item">
              <span className="roles-summary-icon">✓</span>
              <div><strong>{roles.filter((role) => role.is_system).length}</strong><span>System roles</span></div>
            </div>
          </div>

          <div className="roles-section-heading roles-overview-heading">
            <div>
              <h2>Company roles</h2>
              {/* <p>Select a role to view its permissions and assigned members.</p> */}
            </div>
            <span>{roles.length} roles</span>
          </div>

          {roles.length === 0 ? (
            <div className="roles-empty-state">
              <h2>No roles found</h2>
              <p>Create a custom role to get started.</p>
            </div>
          ) : (
            <div className="roles-card-grid">
              {roles.map((role) => (
                <article className="roles-card" key={role.id}>
                  <div className="roles-card-top">
                    <span className="roles-card-icon">♙</span>
                    <div className="roles-card-badges">
                      {role.is_protected && <span className="roles-badge roles-badge-protected">Protected</span>}
                      {role.is_system && !role.is_protected && <span className="roles-badge">System role</span>}
                      {!role.is_system && <span className="roles-badge">Custom role</span>}
                    </div>
                  </div>
                  <h3>{role.name}</h3>
                  <p className="roles-card-description">{role.description || ""}</p>
                  <div className="roles-card-meta">
                    <span>♙ {canViewUsers ? roleUserCount(role.id) : "—"} members</span>
                    <span>▦ {canViewPermissions ? role.permissions.length : "—"} permissions</span>
                  </div>
                  <button type="button" className="roles-card-link" onClick={() => openRole(role)}>
                    View details <span aria-hidden="true">→</span>
                  </button>
                </article>
              ))}
            </div>
          )}
        </>
      ) : selectedRole ? (
        <div className="roles-detail-card">
          <div className="roles-detail-header">
            <div className="roles-detail-identity">
              <span className="roles-detail-icon">♙</span>
              <div>
                <div className="roles-detail-title">
                  <h2>{selectedRole.name}</h2>
                  {selectedRole.is_protected && <span className="roles-badge roles-badge-protected">Protected</span>}
                  {selectedRole.is_system && !selectedRole.is_protected && <span className="roles-badge">System role</span>}
                  {!selectedRole.is_system && <span className="roles-badge">Custom role</span>}
                </div>
                <p>{selectedRole.description || "No description provided."}</p>
              </div>
            </div>
            <div className="roles-detail-actions">
              {roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canRename && (
                <button type="button" className="management-secondary-button" onClick={() => {
                  setEditingRole((current) => !current);
                  setRoleName(selectedRole.name);
                  setRoleDescription(selectedRole.description ?? "");
                }}>
                  {editingRole ? "Cancel edit" : "Edit role"}
                </button>
              )}
              {roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canDelete && (
                <button type="button" className="management-secondary-button" onClick={() => setRoleToDelete(selectedRole)}>
                  Delete
                </button>
              )}
            </div>
          </div>

          {editingRole && (
            <form className="roles-edit-form" onSubmit={handleUpdateRole}>
              <label>
                Role name
                <input value={roleName} onChange={(event) => setRoleName(event.target.value)} maxLength={100} required />
              </label>
              <label>
                Description
                <input value={roleDescription} onChange={(event) => setRoleDescription(event.target.value)} maxLength={500} />
              </label>
              <div className="roles-form-actions">
                <button type="button" className="management-secondary-button" onClick={() => setEditingRole(false)} disabled={saving}>Cancel</button>
                <button type="submit" className="management-primary-button" disabled={saving}>{saving ? "Saving..." : "Save changes"}</button>
              </div>
            </form>
          )}

          <div className="roles-tabs" role="group" aria-label="Role details">
            <button type="button" aria-pressed={activeTab === "permissions"} className={activeTab === "permissions" ? "active" : ""} onClick={() => setActiveTab("permissions")}>
              Permissions
              {canViewPermissions && <span>{selectedRole.permissions.length}</span>}
            </button>
            <button type="button" aria-pressed={activeTab === "members"} className={activeTab === "members" ? "active" : ""} onClick={() => setActiveTab("members")}>
              Assigned Users
              {canViewUsers && <span>{assignedMembers.length}</span>}
            </button>
            <button type="button" aria-pressed={activeTab === "description"} className={activeTab === "description" ? "active" : ""} onClick={() => setActiveTab("description")}>
              Description
            </button>
          </div>

          {activeTab === "permissions" && (
            <div className="roles-tab-panel">
              {!canViewPermissions ? (
                <div className="roles-inline-notice">You do not have permission to view role permissions.</div>
              ) : (
                <>
                  <div className="roles-permission-toolbar">
                    <div>
                      <h3>Role permissions</h3>
                      <p>{selectedVisibleCount} selected of {permissions.length} available permissions</p>
                    </div>
                    <div className="roles-permission-actions">
                      <label className="roles-search">
                        <span aria-hidden="true">⌕</span>
                        <input value={permissionSearch} onChange={(event) => setPermissionSearch(event.target.value)} placeholder="Search permissions..." aria-label="Search permissions" />
                      </label>
                      {roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canEditPermissions && (
                        <button type="button" className="management-secondary-button" onClick={() => setSelectedPermissionIds((current) =>
                          permissions.every((permission) => current.includes(permission.id))
                            ? current.filter((id) => !visiblePermissionIds.has(id))
                            : [...new Set([...current, ...permissions.map((permission) => permission.id)])],
                        )}>
                          {permissions.length > 0 && permissions.every((permission) => selectedPermissionIds.includes(permission.id))
                            ? "Clear all"
                            : "Select all"}
                        </button>
                      )}
                      {roleEditControls(selectedRole, { canUpdate, canEditPermissions, canDelete, canManageRoleMembers }).canEditPermissions && (
                        <button type="button" className="management-primary-button" onClick={() => void handleSavePermissions()} disabled={saving}>
                          {saving ? "Saving..." : "Save permissions"}
                        </button>
                      )}
                    </div>
                  </div>

                  {selectedRole.is_protected && (
                    <div className="roles-inline-notice">Protected role permissions are managed by the platform and cannot be changed here.</div>
                  )}
                  {!selectedRole.is_protected && !canUpdatePermissions && (
                    <div className="roles-inline-notice">You have read-only access to these permissions.</div>
                  )}
                  {selectedPermissionIds.some((id) => !visiblePermissionIds.has(id)) && (
                    <div className="roles-inline-notice">This role also holds permissions from unavailable modules. Saving edits to the visible permissions preserves those grants.</div>
                  )}

                  {permissionSections.length === 0 ? (
                  {permissionSections.length === 0 ? (
                    <div className="roles-empty-state"><p>No permissions match your search.</p></div>
                  ) : (
                    <div className="roles-permission-groups">
                      {permissionSections.map((section) => {
                        const items = section.items;
                        const selectedCount = items.filter((permission) => selectedPermissionIds.includes(permission.id)).length;
                      {permissionSections.map((section) => {
                        const items = section.items;
                        const selectedCount = items.filter((permission) => selectedPermissionIds.includes(permission.id)).length;
                        return (
                          <section className="roles-permission-category" key={section.key} aria-label={section.label}>
                          <section className="roles-permission-category" key={section.key} aria-label={section.label}>
                            <div className="roles-category-header">
                              <h4 className="roles-category-title">{section.label}</h4>
                              <span className="roles-category-count">{selectedCount} / {items.length}</span>
                              <h4 className="roles-category-title">{section.label}</h4>
                              <span className="roles-category-count">{selectedCount} / {items.length}</span>
                            </div>
                            <PermissionMatrix
                              items={items}
                              groupKey={section.key}
                              label={section.label}
                              selectedPermissionIds={selectedPermissionIds}
                              disabled={!canEditPermissions || selectedRole.is_protected || saving}
                              onToggle={togglePermission}
                            />
                            <PermissionMatrix
                              items={items}
                              groupKey={section.key}
                              label={section.label}
                              selectedPermissionIds={selectedPermissionIds}
                              disabled={!canEditPermissions || selectedRole.is_protected || saving}
                              onToggle={togglePermission}
                            />
                          </section>
                        );
                      })}
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {activeTab === "members" && (
            <div className="roles-tab-panel">
              {!canViewUsers ? (
                <div className="roles-inline-notice">You do not have permission to view company members.</div>
              ) : (
                <>
                  <div className="roles-members-toolbar">
                    <div>
                      <h3>Assigned users</h3>
                      <p>{assignedMembers.length} active members have this role.</p>
                    </div>
                    {canManageRoleMembers && !selectedRole.is_protected && (
                      <div className="roles-add-member">
                        <label className="roles-search">
                          <span aria-hidden="true">⌕</span>
                          <input
                            value={memberSearch}
                            onChange={(event) => setMemberSearch(event.target.value)}
                            placeholder="Find a company member..."
                            aria-label="Find a company member"
                          />
                        </label>
                        <select aria-label="Select member to add" value={memberToAdd ?? ""} onChange={(event) => setMemberToAdd(event.target.value ? Number(event.target.value) : null)}>
                          <option value="">Select member</option>
                          {availableMembers.map((member) => (
                            <option key={member.id} value={member.id}>{memberName(member)} · {member.email}</option>
                          ))}
                        </select>
                        <button type="button" className="management-primary-button" onClick={() => void handleAddMember()} disabled={!memberToAdd || saving}>
                          {saving ? "Saving..." : "Add user"}
                        </button>
                      </div>
                    )}
                  </div>

                  {assignedMembers.length === 0 ? (
                    <div className="roles-empty-state"><p>No active members are assigned to this role.</p></div>
                  ) : (
                    <div className="roles-member-list">
                      {assignedMembers.map((member) => {
                        const hasProtectedRole = member.assigned_roles.some((assignedRole) =>
                          roles.some((role) => role.id === assignedRole.id && role.is_protected),
                        );
                        return (
                          <div className="roles-member-row" key={member.id}>
                            <span className="roles-member-avatar">{initials(memberName(member)) || "U"}</span>
                            <div className="roles-member-info">
                              <strong>{memberName(member)}</strong>
                              <small>{member.email}</small>
                            </div>
                            <div className="roles-member-role-tags">
                              {member.assigned_roles.map((role) => <span key={role.id}>{role.name}</span>)}
                            </div>
                            {canManageRoleMembers && !selectedRole.is_protected && (
                              <button
                                type="button"
                                className="roles-remove-member"
                                onClick={() => void handleRemoveMember(member)}
                                disabled={saving || hasProtectedRole}
                                title={hasProtectedRole ? "Members with a protected role cannot be changed here." : "Remove this role from the member"}
                              >
                                Remove
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                  {!canAssignRoles && <div className="roles-inline-notice">You can view assigned users but do not have permission to change role assignments.</div>}
                  {selectedRole.is_protected && <div className="roles-inline-notice">The protected Company Admin role cannot be assigned or removed from this screen.</div>}
                </>
              )}
            </div>
          )}

          {activeTab === "description" && (
            <div className="roles-tab-panel roles-description-panel">
              <h3>Role description</h3>
              <p>{selectedRole.description || "No description has been added for this role."}</p>
              {!selectedRole.is_protected && canUpdate && (
                <button type="button" className="management-secondary-button" onClick={() => {
                  setRoleName(selectedRole.name);
                  setRoleDescription(selectedRole.description ?? "");
                  setEditingRole(true);
                }}>
                  Edit description
                </button>
              )}
              <dl>
                <div><dt>Role type</dt><dd>{selectedRole.is_protected ? "Protected system role" : selectedRole.is_system ? "System role" : "Custom role"}</dd></div>
                <div><dt>Assigned members</dt><dd>{canViewUsers ? roleUserCount(selectedRole.id) : "Restricted"}</dd></div>
                <div><dt>Assigned permissions</dt><dd>{canViewPermissions ? selectedRole.permissions.length : "Restricted"}</dd></div>
                <div><dt>Role identifier</dt><dd>{selectedRole.slug}</dd></div>
              </dl>
            </div>
          )}
        </div>
      ) : (
        <div className="roles-empty-state"><p>Select a role from the overview.</p></div>
      )}

      {roleToDelete && (
        <ConfirmDialog open title={`Delete ${roleToDelete.name}?`}
          message="This will remove the custom role and its role assignments. This action cannot be undone."
          confirmText="Delete role" loading={saving} loadingText="Deleting..."
          onCancel={() => setRoleToDelete(null)} onConfirm={() => void handleDeleteRole()} />
      )}
    </section>
  );
}
