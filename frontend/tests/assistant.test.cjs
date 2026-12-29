const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { failureText, pageLink, targetPath } = require(path.join(__dirname, "../src/features/assistant/targets.ts"));
const { accessDescriptors } = require(path.join(__dirname, "../src/app/navigation/access.ts"));

const available = (...keys) => keys.map((key) => ({ key, installation_status: "installed", is_enabled: true, can_access: true, status: "available" }));
const grants = (...held) => (permission) => held.includes(permission);
const both = available("hrms", "project_management");

test("a page link needs its permission and its module", () => {
  const own = grants("project_management.tasks.view_own");
  assert.deepEqual(pageLink("my-tasks", own, both), { label: "My Tasks", path: "/projects/my-tasks" });
  assert.equal(pageLink("my-tasks", grants(), both), null);
  assert.equal(pageLink("my-tasks", own, []), null);
  assert.equal(pageLink("my-tasks", own, [{ ...both[1], can_access: false }]), null);
});

test("an unknown page or record type gives no link", () => {
  const all = () => true;
  for (const id of ["", undefined, "https://example.com", "constructor"]) assert.equal(pageLink(id, all, both), null);
  assert.equal(targetPath(undefined, all, both), null);
  for (const type of ["invoice", "constructor", "__proto__"]) assert.equal(targetPath({ type, id: "1" }, all, both), null);
});

test("a page hidden only from the menu can still be linked", () => {
  assert.equal(pageLink("request-leave", grants("hrms.leave.request", "hrms.leave.view_own"), both).path, "/hrms/leave/request");
});

test("record links need access and encode the id", () => {
  const task = { type: "task", id: "../../users?x=1" };
  assert.equal(targetPath(task, grants("project_management.tasks.view_project"), both), "/projects/tasks/..%2F..%2Fusers%3Fx%3D1");
  assert.equal(targetPath(task, grants("project_management.submissions.review"), both), null, "reviewing alone does not open a task");
  assert.equal(targetPath({ type: "project", id: "7" }, grants("project_management.projects.view_own"), both), "/projects/list/7");
  assert.equal(targetPath({ type: "employee", id: "7" }, grants("hrms.employee.view_own"), both), null);
  assert.equal(targetPath({ type: "employee", id: "7" }, grants("hrms.employee.view_team"), both), "/hrms/employees/7");
  assert.equal(targetPath({ type: "employee", id: "7" }, grants("hrms.employee.view_team"), available("project_management")), null);
});

test("record links match real routes", () => {
  const app = fs.readdirSync(path.join(__dirname, "../src/app"), { recursive: true })
    .filter((file) => /\.tsx?$/.test(file)).map((file) => fs.readFileSync(path.join(__dirname, "../src/app", file), "utf8")).join("\n");
  const features = ["project-management", "hrms"].map((name) => fs.readdirSync(path.join(__dirname, "../src/features", name), { recursive: true })
    .filter((file) => /\.tsx?$/.test(file)).map((file) => fs.readFileSync(path.join(__dirname, "../src/features", name, file), "utf8")).join("\n")).join("\n");
  for (const route of ["tasks/:", "list/:", "employees/:"]) assert.ok((app + features).includes(route), route);
  assert.equal(new Set(accessDescriptors.map((entry) => entry.id)).size, accessDescriptors.length);
});

test("each failure has its own next step", () => {
  const texts = [undefined, 403, 409, 429, 503, 500].map(failureText);
  assert.equal(new Set(texts).size, texts.length);
  assert.match(failureText(503), /Suggested questions still work/);
});
