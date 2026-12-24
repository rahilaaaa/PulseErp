const assert = require("node:assert/strict");
const path = require("node:path");
const { attendanceButtonStates, attendanceControls } = require(path.join(__dirname, "../src/features/hrms/attendanceAccess.ts"));

const grants = (list) => {
  const set = new Set(list);
  return (permission) => set.has(permission);
};
const states = (list, extra = {}) => attendanceButtonStates({
  controls: attendanceControls(grants(list)), historyLoaded: true, hasOpenRecord: false, busy: false, ...extra,
});

// Action-only: no history request is allowed, and each action is independent.
const bothActions = ["hrms.attendance.check_in", "hrms.attendance.check_out"];
assert.deepEqual(attendanceControls(grants(bothActions)), { loadHistory: false, canCheckIn: true, canCheckOut: true });
assert.deepEqual(states(bothActions), { checkInDisabled: false, checkOutDisabled: false });

// Check-in only: no check-out control is offered.
assert.deepEqual(attendanceControls(grants(["hrms.attendance.check_in"])), { loadHistory: false, canCheckIn: true, canCheckOut: false });

// History readers: an open record disables check-in; no open record disables check-out.
const viewer = ["hrms.attendance.view_own", ...bothActions];
assert.equal(attendanceControls(grants(viewer)).loadHistory, true);
assert.deepEqual(states(viewer, { hasOpenRecord: true }), { checkInDisabled: true, checkOutDisabled: false });
assert.deepEqual(states(viewer, { hasOpenRecord: false }), { checkInDisabled: false, checkOutDisabled: true });

// While history is loading, and while an action is running, both buttons are disabled.
assert.deepEqual(states(viewer, { historyLoaded: false }), { checkInDisabled: true, checkOutDisabled: true });
assert.deepEqual(states(bothActions, { busy: true }), { checkInDisabled: true, checkOutDisabled: true });

// The legacy view grant also counts as personal history.
assert.equal(attendanceControls(grants(["hrms.attendance.view"])).loadHistory, true);

// Team or company-wide attendance read does not authorize the user's own history.
assert.equal(attendanceControls(grants(["hrms.attendance.view_team", "hrms.attendance.view_all"])).loadHistory, false);

// No grants: no history and no actions.
assert.deepEqual(attendanceControls(grants([])), { loadHistory: false, canCheckIn: false, canCheckOut: false });

console.log("HRMS attendance control checks passed.");
