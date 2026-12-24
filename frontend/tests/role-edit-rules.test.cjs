const assert = require("node:assert/strict");
const path = require("node:path");

const { roleEditControls } = require(path.join(__dirname, "../src/features/authorization/roleEditRules.ts"));

const ALL = { canUpdate: true, canEditPermissions: true, canDelete: true, canManageRoleMembers: true };
const NONE = { canUpdate: false, canEditPermissions: false, canDelete: false, canManageRoleMembers: false };

const protectedAdmin = { is_system: true, is_protected: true };
const legacyAdmin = { is_system: true, is_protected: false };
const basicMember = { is_system: true, is_protected: false };
const custom = { is_system: false, is_protected: false };

// Protected role: nothing can be changed, by anyone.
assert.deepEqual(roleEditControls(protectedAdmin, ALL), {
  canRename: false, canEditPermissions: false, canDelete: false, canManageRoleMembers: false,
}, "protected role is read-only even for full managers");

// Non-protected system roles: editable by holders of the right permission, never deletable.
for (const role of [legacyAdmin, basicMember]) {
  assert.deepEqual(roleEditControls(role, ALL), {
    canRename: true, canEditPermissions: true, canDelete: false, canManageRoleMembers: true,
  }, `non-protected system role ${JSON.stringify(role)} follows permissions, not deletion`);
}

// Custom roles: follow the caller's permissions, including deletion.
assert.deepEqual(roleEditControls(custom, ALL), {
  canRename: true, canEditPermissions: true, canDelete: true, canManageRoleMembers: true,
});

// Callers without the permissions get nothing, even on a custom role.
assert.deepEqual(roleEditControls(custom, NONE), {
  canRename: false, canEditPermissions: false, canDelete: false, canManageRoleMembers: false,
});

// Each capability is independent: permission editing alone does not allow renaming.
assert.deepEqual(roleEditControls(legacyAdmin, { ...NONE, canEditPermissions: true }), {
  canRename: false, canEditPermissions: true, canDelete: false, canManageRoleMembers: false,
});

console.log("role-edit-rules: all assertions passed");
