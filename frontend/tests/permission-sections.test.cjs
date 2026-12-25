const assert = require("node:assert/strict");
const test = require("node:test");
const { getPermissionSections } = require("../src/features/authorization/permissionSections.ts");

const catalog = [
  ["core", "parties.view"],
  ["core", "billing.view", "billing", "Billing"],
  ["core", "users.update", "users", "Users & Memberships"],
  ["hrms", "hrms.employee.view_team", "hrms_employee", "HRMS · Employee"],
  ["hrms", "hrms.attendance.view", "hrms_attendance", "HRMS · Attendance"],
  ["project_management", "project_management.task.view", "project_management", "Project Management"],
  ["core", "parties.manage", "other", "Other"],
].map(([module_key, codename, category, category_label], id) => ({
  id, module_key, codename, category, category_label, name: codename, description: "",
}));

test("each permission appears once in its module, including uncategorized core permissions in System", () => {
  const sections = getPermissionSections(catalog, "");
  assert.deepEqual(sections.map(section => section.label), ["System", "HRMS", "Project Management"]);
  assert.deepEqual(sections[0].items, catalog.filter(item => item.module_key === "core"));
  const items = sections.flatMap(section => section.items);
  assert.deepEqual(items.map(item => item.id).sort(), catalog.map(item => item.id));
});

test("search includes section and category labels and omits empty sections", () => {
  for (const [query, ids] of [
    [" system ", [0, 1, 2, 6]], ["billing", [1]], ["memberships", [2]], ["other", [0, 6]],
    ["HRMS", [3, 4]], ["attendance", [4]], ["view_team", [3]], ["Project Management", [5]], ["absent", []],
  ]) {
    const result = getPermissionSections(catalog, query);
    assert.equal(result.length, ids.length ? 1 : 0, query);
    assert.deepEqual(result.flatMap(section => section.items.map(item => item.id)), ids, query);
  }
});
