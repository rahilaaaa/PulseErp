// Attendance access rules for My Attendance. Pure functions, so the rules are testable without rendering.

export interface AttendanceControls {
  /** May request attendance/me/. True only with a personal view grant (or the legacy view grant). */
  loadHistory: boolean;
  canCheckIn: boolean;
  canCheckOut: boolean;
}

export function attendanceControls(hasPermission: (permission: string) => boolean): AttendanceControls {
  return {
    loadHistory: hasPermission("hrms.attendance.view_own") || hasPermission("hrms.attendance.view"),
    canCheckIn: hasPermission("hrms.attendance.check_in"),
    canCheckOut: hasPermission("hrms.attendance.check_out"),
  };
}

interface ButtonInput {
  controls: AttendanceControls;
  historyLoaded: boolean;
  hasOpenRecord: boolean;
  busy: boolean;
}

/**
 * With history, an open record decides which action is possible. Without history the server decides:
 * both buttons stay enabled, and a rejected action shows the server's message.
 */
export function attendanceButtonStates({ controls, historyLoaded, hasOpenRecord, busy }: ButtonInput) {
  const waiting = controls.loadHistory && !historyLoaded;
  const knowsState = controls.loadHistory;
  return {
    checkInDisabled: busy || waiting || (knowsState && hasOpenRecord),
    checkOutDisabled: busy || waiting || (knowsState && !hasOpenRecord),
  };
}
