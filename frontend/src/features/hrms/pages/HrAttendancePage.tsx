import Pagination from "../../../shared/components/Pagination";
import { useEffect, useRef, useState } from "react";
import { correctAttendance, getAttendance, getAttendanceSummary } from "../api";
import type { AttendanceRecord, AttendanceSummary } from "../types";
import { HrmsFeedback, HrmsHeader, HrmsTable, Metrics, StatusBadge } from "../components/HrmsUi";
import FormDialog from "../../../shared/components/FormDialog";
import type { FormEvent } from "react";
import { usePermissions } from "../../authorization/usePermissions";

export default function HrAttendancePage() {
  const { hasPermission } = usePermissions();
  const [historyPage, setHistoryPage] = useState(1);
  const [historyCount, setHistoryCount] = useState(0);
  const [records, setRecords] = useState<AttendanceRecord[]>([]); const [summary, setSummary] = useState<AttendanceSummary | null>(null); const [date, setDate] = useState(""); const [error, setError] = useState("");
  const [editing, setEditing] = useState<AttendanceRecord | null>(null);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [success, setSuccess] = useState("");
  const latestRequest = useRef(0);
  const messageFrom = (caught: unknown, fallback: string) => { const data = (caught as { response?: { data?: unknown } }).response?.data; if (!data || typeof data !== "object") return fallback; return Object.entries(data as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || fallback; };
  const load = (selected?: string) => {
    const request = ++latestRequest.current;
    return Promise.all([
        getAttendance({ page: String(historyPage), ...(selected ? { date_from: selected, date_to: selected } : {}) }),
        getAttendanceSummary(selected),
      ])
      .then(([items, totals]) => {
        if (request !== latestRequest.current) return;
        setError("");
        setRecords(items.results); setHistoryCount(items.count);
        setSummary(totals);
      }).catch((caught) => {
        if (request !== latestRequest.current) return;
        setRecords([]);
        setSummary(null);
        setError(messageFrom(caught, "Unable to load company attendance."));
      }).finally(() => {
        if (request !== latestRequest.current) return;
        setLoading(false);
      });
  };
  useEffect(() => {
    void load(date);
    return () => { latestRequest.current += 1; };
  }, [historyPage]);

  const correct = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editing || saving) return;
    const data = new FormData(event.currentTarget);
    setSaving(true);
    setFormError("");
    setSuccess("");
    try {
      await correctAttendance(editing.id, {
        check_in_at: String(data.get("check_in_at")),
        check_out_at: String(data.get("check_out_at")) || null,
        reason: String(data.get("reason")),
      });
      setEditing(null);
      setSuccess("Attendance record corrected.");
      setLoading(true);
      setError("");
      await load(date);
    } catch (caught) {
      setFormError(messageFrom(caught, "Unable to correct attendance."));
    } finally {
      setSaving(false);
    }
  };

  return <section className="hrms-page">
    <HrmsHeader title="Attendance Management" actions={<label>Date<input type="date" value={date}
      onChange={(event) => { setDate(event.target.value); setLoading(true); setError(""); void load(event.target.value); }} /></label>} />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {success && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
    {summary && !loading && <div className="hrms-card"><Metrics items={[
      { label: "Present", value: summary.present },
      { label: "Incomplete", value: summary.incomplete },
      { label: "Absent", value: summary.absent_available ? summary.absent : "Not calculated" },
      { label: "Active employees", value: summary.total_active_employees },
    ]} /></div>}
    <HrmsTable title="Attendance records" loading={loading} error={error} empty={!records.length && "No matching attendance records."}>
      <thead><tr><th>Employee</th><th>Date</th><th>Check-in</th><th>Check-out</th><th>Status</th>{hasPermission("hrms.attendance.manage") && <th>Actions</th>}</tr></thead><tbody>{records.map((item) => <tr key={item.id}><td>{item.employee_name}</td><td>{item.attendance_date}</td><td>{new Date(item.check_in_at).toLocaleString()}</td><td>{item.check_out_at ? new Date(item.check_out_at).toLocaleString() : "—"}</td><td><StatusBadge status={item.status} /></td>{hasPermission("hrms.attendance.manage") && <td><button type="button" onClick={() => { setFormError(""); setEditing(item); }}>Correct</button></td>}</tr>)}</tbody>
    </HrmsTable>
    {editing && <FormDialog title="Correct attendance" onClose={() => { if (!saving) setEditing(null); }}>
      <form className="hrms-form" onSubmit={correct}>
        <p>{editing.employee_name} · {editing.attendance_date}</p>
        {formError && <HrmsFeedback kind="error">{formError}</HrmsFeedback>}
        <label>Check-in timestamp (ISO format)<input name="check_in_at" defaultValue={editing.check_in_at} required /></label>
        <label>Check-out timestamp (optional, ISO format)<input name="check_out_at" defaultValue={editing.check_out_at ?? ""} /></label>
        <label>Reason for correction<textarea name="reason" required /></label>
        <div className="hrms-actions">
          <button type="button" disabled={saving} onClick={() => setEditing(null)}>Cancel</button>
          <button className="hrms-primary" disabled={saving}>{saving ? "Saving…" : "Save correction"}</button>
        </div>
      </form>
    </FormDialog>}
  <Pagination page={historyPage} count={historyCount} onChange={setHistoryPage} label="Attendance" /></section>;
}
