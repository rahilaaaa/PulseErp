const assert = require("node:assert/strict");
const path = require("node:path");
const { accessDescriptors, accessRule, hasAccess, hasRequiredPermissions } = require(path.join(__dirname, "../src/app/navigation/access.ts"));

// Phase 3C acceptance profiles: effective grants for synthetic QA accounts.
const HRMS_MODULE = [{ key: "hrms", installation_status: "installed", is_enabled: true, can_access: true, status: "available" }];
const HRMS_IDS = ["my-attendance", "my-leave", "request-leave", "holidays", "employees", "attendance-management", "leave-management", "leave-approvals"];
const LEGACY_ALL = ["hrms.employee.view", "hrms.attendance.view", "hrms.leave.view"];
const ALL_ACTIVE_HRMS = [
  "hrms.employee.view", "hrms.employee.view_own", "hrms.employee.view_team", "hrms.employee.view_all", "hrms.employee.manage",
  "hrms.department.view", "hrms.department.manage", "hrms.designation.view", "hrms.designation.manage",
  "hrms.attendance.view", "hrms.attendance.view_own", "hrms.attendance.view_team", "hrms.attendance.view_all",
  "hrms.attendance.check_in", "hrms.attendance.check_out", "hrms.attendance.manage",
  "hrms.leave.view", "hrms.leave.view_own", "hrms.leave.view_team", "hrms.leave.view_all",
  "hrms.leave.request", "hrms.leave.decide", "hrms.leave.manage", "hrms.holiday.view", "hrms.holiday.manage",
];

function visibleHrmsIds(grants, modules = HRMS_MODULE) {
  const granted = new Set(grants);
  const ids = accessDescriptors.filter((rule) => rule.module === "hrms" && rule.placement !== "hidden"
    && hasAccess(rule, (permission) => granted.has(permission), modules, true)).map((rule) => rule.id);
  assert.equal(new Set(ids).size, ids.length, "navigation must not duplicate entries");
  return ids.filter((id) => HRMS_IDS.includes(id)).sort();
}

const expect = (grants, expected, label) => {
  const actual = visibleHrmsIds(grants);
  assert.deepEqual(actual, [...expected].sort(), `${label}: visible HRMS navigation`);
};

expect(["hrms.employee.view_own", "hrms.attendance.view_own", "hrms.leave.view_own"],
  ["my-attendance", "my-leave"], "own-only employee");
expect(["hrms.attendance.view_own"], ["my-attendance"], "own-only attendance");
expect(["hrms.leave.view_own"], ["my-leave"], "own-only leave");
expect(["hrms.employee.view_team", "hrms.attendance.view_team", "hrms.leave.view_team"],
  ["attendance-management", "employees", "leave-management"], "team-only reader");
expect(["hrms.employee.view_all", "hrms.attendance.view_all", "hrms.leave.view_all"],
  ["attendance-management", "employees", "leave-management"], "company-wide reader without management actions");
expect(["hrms.leave.view_own", "hrms.leave.view_team"], ["leave-management", "my-leave"], "own plus team union");
expect(["hrms.leave.request"], ["request-leave"], "request-only leave user");
expect(["hrms.employee.manage"], ["employees"], "manage-only user (options and create, no read grant)");
expect(["hrms.attendance.check_in", "hrms.attendance.check_out"], ["my-attendance"], "action-only attendance user");
expect(["hrms.attendance.check_in"], ["my-attendance"], "check-in-only user");
expect(["hrms.attendance.view_team", "hrms.attendance.view_all"], ["attendance-management"], "team or company attendance read does not open own attendance");
expect(["hrms.leave.request", "hrms.leave.view_own"], ["my-leave"], "request plus own leave: single entry");
expect(["hrms.leave.request", "hrms.leave.view_all"], ["leave-management", "request-leave"], "request plus company-wide view");
expect(["hrms.leave.decide"], ["leave-approvals"], "decision-only approver");
expect(["hrms.employee.view_all", "hrms.employee.manage", "hrms.attendance.view_all", "hrms.attendance.manage",
  "hrms.leave.view_all", "hrms.leave.manage", "hrms.leave.decide"],
  ["attendance-management", "employees", "leave-management", "leave-approvals"], "authorized management user");
expect(LEGACY_ALL, ["attendance-management", "employees", "leave-management", "my-attendance", "my-leave"], "legacy-only user");
expect(["hrms.leave.view", "hrms.leave.view_all"], ["leave-management", "my-leave"], "mixed legacy and new grants");
expect(ALL_ACTIVE_HRMS, ["attendance-management", "employees", "holidays", "leave-approvals", "leave-management", "my-attendance", "my-leave"],
  "legacy owner (every active permission)");

// Direct URL access follows the same descriptors used by route guards.
const granted = (...grants) => (permission) => grants.includes(permission);
assert.equal(hasRequiredPermissions(accessRule("request-leave"), granted("hrms.leave.request", "hrms.leave.view_own")), true,
  "direct URL to request page stays reachable while My Leave is also visible");
assert.equal(hasRequiredPermissions(accessRule("employees"), granted("hrms.employee.view_own")), false,
  "own-only users cannot open the employee directory by URL");
assert.equal(hasRequiredPermissions(accessRule("leave-approvals"), granted("hrms.leave.decide")), true,
  "decision-only users can open approvals without leave read");
assert.equal(hasRequiredPermissions(accessRule("my-leave"), granted("hrms.leave.view_team")), false,
  "team-only readers cannot open personal leave");

// Direct URL access follows the same descriptors as the sidebar.
const hasGrant = (grants) => (permission) => grants.includes(permission);
assert.equal(hasAccess(accessRule("my-attendance"), hasGrant(["hrms.attendance.check_out"]), HRMS_MODULE, true), true, "action-only users reach My Attendance by URL");
assert.equal(hasAccess(accessRule("attendance-management"), hasGrant(["hrms.attendance.check_in"]), HRMS_MODULE, true), false, "action-only users cannot open attendance management");
assert.equal(hasAccess(accessRule("employees"), hasGrant(["hrms.employee.manage"]), HRMS_MODULE, true), true, "manage-only users reach the employee page by URL");
assert.equal(hasAccess(accessRule("employees"), hasGrant(["hrms.department.view"]), HRMS_MODULE, true), false, "lookup read alone does not open the employee page");

// Revocation removes entries immediately from the same descriptors.
assert.deepEqual(visibleHrmsIds(["hrms.attendance.view_own"]), ["my-attendance"]);
assert.deepEqual(visibleHrmsIds([]), []);

// Module disablement removes every HRMS entry regardless of grants.
assert.deepEqual(visibleHrmsIds(ALL_ACTIVE_HRMS, [{ ...HRMS_MODULE[0], is_enabled: false }]), []);
assert.deepEqual(visibleHrmsIds(ALL_ACTIVE_HRMS, []), []);

console.log("HRMS access scenario checks passed.");
