import Pagination from "../../../shared/components/Pagination";
import { useCallback, useEffect, useState } from "react";
import { checkIn, checkOut, getMyAttendance } from "../api";
import type { AttendanceRecord } from "../types";
import { HrmsFeedback, HrmsHeader, HrmsTable, StatusBadge } from "../components/HrmsUi";
import { linkedRowProps, useLinkedRecord } from "../useLinkedRecord";
import { usePermissions } from "../../authorization/usePermissions";
import { attendanceButtonStates, attendanceControls } from "../attendanceAccess";

function formatDuration(seconds: number | null) { if (seconds === null) return "—"; return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`; }

const messageFrom = (caught: unknown, fallback: string) => { const data = (caught as { response?: { data?: unknown } }).response?.data; if (!data || typeof data !== "object") return fallback; return Object.entries(data as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || fallback; };

export default function AttendancePage() {
  const [historyPage, setHistoryPage] = useState(1);
  const [historyCount, setHistoryCount] = useState(0);

  const { hasPermission } = usePermissions();
  const controls = attendanceControls(hasPermission);
  const [latestRecords, setLatestRecords] = useState<AttendanceRecord[]>([]);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loaded, setLoaded] = useState(false);
  const linkedId = useLinkedRecord("record", loaded);

  // History is requested only with a personal read grant.
  const loadHistory = useCallback((isCurrent: () => boolean = () => true) =>
    getMyAttendance({ page: String(historyPage) })
      .then(({ results, count }) => {
        setHistoryCount(count);
        if (!isCurrent()) return;
        setRecords(results);
        if (historyPage === 1) setLatestRecords(results);
        setLoaded(true);
      })
      .catch((caught: unknown) => {
        if (!isCurrent()) return;
        const status = (caught as { response?: { status?: number } }).response?.status;
        setError(status === 404
          ? "No employee record is linked to your membership. Ask HR to link you before using attendance."
          : messageFrom(caught, "Unable to load attendance."));
      }), [setError, historyPage]);
  const { loadHistory: historyAllowed } = controls;
  useEffect(() => {
    if (!historyAllowed) return;
    let active = true;
    void loadHistory(() => active);
    return () => { active = false; };
  }, [historyAllowed, loadHistory]);

  const open = controls.loadHistory ? latestRecords.find((item) => item.status === "incomplete") : undefined;
  const today = controls.loadHistory ? latestRecords[0] : undefined;
  const states = attendanceButtonStates({ controls, historyLoaded: !historyAllowed || loaded, hasOpenRecord: Boolean(open), busy });

  // Each control runs its own action. The response carries only the time of that action for callers without read access.
  const action = async (kind: "in" | "out") => {
    setBusy(true); setError(""); setSuccess("");
    try {
      const result = kind === "in" ? await checkIn() : await checkOut();
      const stamp = kind === "in" ? result.check_in_at : result.check_out_at;
      setSuccess(`${kind === "in" ? "Checked in" : "Checked out"}${stamp ? ` at ${new Date(stamp).toLocaleTimeString()}` : ""}.`);
      if (controls.loadHistory) await loadHistory();
    } catch (caught) {
      setError(messageFrom(caught, "The attendance action could not be completed."));
    } finally { setBusy(false); }
  };

  return <section className="hrms-page">
    <HrmsHeader title="My Attendance" actions={<div className="hrms-actions">
      {controls.canCheckIn && <button className="hrms-primary" disabled={states.checkInDisabled} onClick={() => void action("in")}>Check in</button>}
      {controls.canCheckOut && <button disabled={states.checkOutDisabled} onClick={() => void action("out")}>Check out</button>}
    </div>} />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {success && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
    {!controls.loadHistory && <HrmsFeedback>Attendance history is not part of your access. Use the buttons above to record your check-in or check-out.</HrmsFeedback>}
    {controls.loadHistory && loaded && <section className="hrms-card">
      <h2>Latest attendance</h2>
      <div className="hrms-profile">
        <p><strong>Date</strong>{today?.attendance_date || "No attendance yet"}</p>
        <p><strong>Status</strong><span><StatusBadge status={open ? "incomplete" : today?.status || "Not checked in"} /></span></p>
        <p><strong>Check-in</strong>{today?.check_in_at ? new Date(today.check_in_at).toLocaleTimeString() : "—"}</p>
        <p><strong>Check-out</strong>{today?.check_out_at ? new Date(today.check_out_at).toLocaleTimeString() : "—"}</p>
        <p><strong>Worked duration</strong>{formatDuration(today?.worked_duration_seconds ?? null)}</p>
      </div>
    </section>}
    {controls.loadHistory && <HrmsTable title="Attendance history" loading={!loaded && !error} error={error} empty={!records.length && "No attendance records yet."}>
      <thead><tr><th>Date</th><th>Check-in</th><th>Check-out</th><th>Duration</th><th>Status</th></tr></thead><tbody>{records.map((item) => <tr key={item.id} {...linkedRowProps(item.id, linkedId)}><td>{item.attendance_date}</td><td>{new Date(item.check_in_at).toLocaleString()}</td><td>{item.check_out_at ? new Date(item.check_out_at).toLocaleString() : "—"}</td><td>{formatDuration(item.worked_duration_seconds)}</td><td><StatusBadge status={item.status} /></td></tr>)}</tbody>
    </HrmsTable>}
  <Pagination page={historyPage} count={historyCount} onChange={setHistoryPage} label="History" />
</section>;
}
