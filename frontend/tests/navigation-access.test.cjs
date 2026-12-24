const assert = require("node:assert/strict");
const path = require("node:path");
const { accessRule, hasAccess, hasRequiredPermissions } = require(path.join(__dirname, "../src/app/navigation/access.ts"));

const available = (key) => [{ key, installation_status: "installed", is_enabled: true, can_access: true, status: "available" }];
const permissions = (...grants) => (permission) => grants.includes(permission);

assert.equal(hasAccess(accessRule("overview"), permissions(), [], true), true);
assert.equal(hasAccess(accessRule("overview"), permissions(), [], false), false);
assert.equal(hasAccess(accessRule("my-attendance"), permissions("hrms.attendance.view"), available("hrms"), true), true);
assert.equal(hasAccess(accessRule("my-attendance"), permissions("hrms.attendance.check_in"), available("hrms"), true), true, "action-only users reach My Attendance");
assert.equal(hasAccess(accessRule("holidays"), permissions("hrms.holiday.view"), available("hrms"), true), true);
assert.equal(hasAccess(accessRule("holidays"), permissions("hrms.holiday.view"), [], true), false);
assert.equal(hasAccess(accessRule("my-tasks"), permissions("project_management.tasks.view_own"), available("project_management"), true), true);
assert.equal(hasAccess(accessRule("project-overview"), permissions("project_management.tasks.view_own"), available("project_management"), true), false);
assert.equal(hasRequiredPermissions(accessRule("attendance-management"), permissions("hrms.attendance.view")), true);
assert.equal(hasRequiredPermissions(accessRule("leave-management"), permissions("hrms.leave.view")), true);
assert.equal(hasRequiredPermissions(accessRule("projects"), permissions("project_management.projects.view_all")), true);
assert.equal(hasRequiredPermissions(accessRule("task-board"), permissions("project_management.board.view", "project_management.tasks.view_project")), true);
assert.equal(hasRequiredPermissions(accessRule("task-board"), permissions("project_management.board.view")), false);
assert.equal(hasAccess(accessRule("holidays"), permissions("hrms.holiday.view"), [{ ...available("hrms")[0], can_access: false }], true), false);

console.log("Navigation access descriptor checks passed (14 assertions).");
