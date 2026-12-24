const assert = require("node:assert/strict");
const path = require("node:path");
const { resolveTab, visibleTabs, workLabel, commentEntry, hasMoreMenu, taskReadPermissions } =
  require(path.join(__dirname, "../src/features/project-management/task-workspace/access.ts"));

const none = Object.fromEntries(["submissions", "reviews", "comments", "activity", "edit", "assignee", "reviewer",
  "policy", "start", "cancel", "reopen", "work", "submit", "comment", "draft", "files", "project", "directory"]
  .map(key => [key, false]));
const actions = (...keys) => ({ ...none, ...Object.fromEntries(keys.map(key => [key, true])) });

// Tabs follow server hints only; a known forbidden tab is distinguished from an unknown one.
assert.deepEqual(visibleTabs(none), ["overview"]);
assert.deepEqual(visibleTabs(actions("comments", "submissions")), ["overview", "submissions", "comments"]);
assert.equal(resolveTab(null, none), "overview");
assert.equal(resolveTab("overview", none), "overview");
assert.equal(resolveTab("activity", none), "forbidden");
assert.equal(resolveTab("activity", actions("activity")), "activity");
assert.equal(resolveTab("settings", actions("activity")), "unknown");
assert.equal(resolveTab("constructor", actions("activity")), "unknown");

// A write never implies a read: create-only comment access gets More, not the Comments tab.
assert.equal(commentEntry(actions("comment"), "comments"), "more");
assert.equal(commentEntry(actions("comment", "comments"), "comments"), "toolbar");
assert.equal(commentEntry(actions("comment", "comments"), "overview"), "more");
assert.equal(commentEntry(actions("comments"), "comments"), null);
assert.equal(hasMoreMenu(actions("comment", "comments"), "comments"), false);
assert.equal(hasMoreMenu(actions("cancel"), "overview"), true);

// Primary work label depends on the draft hint and last decision, never on roles.
assert.equal(workLabel(actions("draft"), null), null, "a draft hint without work permission offers nothing");
assert.equal(workLabel(actions("work", "draft"), "changes_requested"), "Continue draft");
assert.equal(workLabel(actions("work"), "changes_requested"), "Resubmit work");
assert.equal(workLabel(actions("work"), "approved"), "Submit work");

assert.deepEqual(taskReadPermissions, ["project_management.tasks.view_own", "project_management.tasks.view_project",
  "project_management.tasks.view_all"]);

console.log("Task workspace access checks passed (20 assertions).");
