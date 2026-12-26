import PaginatedRows from "../../../shared/components/PaginatedRows";
import Pagination from "../../../shared/components/Pagination";
import { usePermissions } from "../../authorization/usePermissions";
import { useCallback, useEffect, useState } from "react";
import { createHoliday, createLeaveType, getHolidays, getLeaveRequests, getLeaveTypes, updateLeaveType } from "../api";
import type { CompanyHoliday, LeaveRequest, LeaveType } from "../types";
import { HrmsFeedback, HrmsHeader, HrmsTable, StatusBadge } from "../components/HrmsUi";
import FormDialog from "../../../shared/components/FormDialog";
import type { FormEvent } from "react";
import { linkedRowProps, useLinkedRecord } from "../useLinkedRecord";

const messageFrom = (caught: unknown, fallback: string) => { const data = (caught as { response?: { data?: unknown } }).response?.data; if (!data || typeof data !== "object") return fallback; return Object.entries(data as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ") || fallback; };

export default function HrLeavePage() {
  const [historyPage, setHistoryPage] = useState(1);
  const [historyCount, setHistoryCount] = useState(0);

  const { hasPermission } = usePermissions();
  const canViewHolidays = hasPermission("hrms.holiday.view");
  const [requests, setRequests] = useState<LeaveRequest[]>([]); const [types, setTypes] = useState<LeaveType[]>([]); const [holidays, setHolidays] = useState<CompanyHoliday[]>([]);
  const [loaded, setLoaded] = useState(false); const linkedId = useLinkedRecord("request", loaded);
  const [status, setStatus] = useState(""); const [error, setError] = useState(""); const [typeName, setTypeName] = useState(""); const [typeAllocation, setTypeAllocation] = useState("12"); const [holidayName, setHolidayName] = useState(""); const [holidayDate, setHolidayDate] = useState("");
  const [editing, setEditing] = useState<LeaveType | null>(null);
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState("");
  const load = useCallback((isCurrent: () => boolean = () => true) =>
    Promise.all([
      getLeaveRequests({ ...(status ? { status } : {}), page: String(historyPage) }),
      getLeaveTypes(),
      canViewHolidays ? getHolidays() : Promise.resolve([]),
    ])
      .then(([page, leaveTypes, companyHolidays]) => {
        if (!isCurrent()) return;
        setRequests(page.results); setHistoryCount(page.count);
        setTypes(leaveTypes);
        setHolidays(companyHolidays);
        setLoaded(true);
        setError("");
      })
      .catch((caught: unknown) => {
        if (isCurrent()) setError(messageFrom(caught, "Unable to load leave management data."));
      }), [status, canViewHolidays, historyPage]);

  useEffect(() => {
    let active = true;
    void load(() => active);
    return () => { active = false; };
  }, [load]);
  const addType = async () => { if (!typeName.trim() || !typeAllocation || Number(typeAllocation) < 0) return; try { await createLeaveType({ name: typeName.trim(), annual_allocation: typeAllocation }); setTypeName(""); setTypeAllocation("12"); setSuccess("Leave type added."); await load(); } catch (caught) { setError(messageFrom(caught, "Unable to create leave type.")); } };
  const editAllocation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editing || saving) return;
    const value = String(new FormData(event.currentTarget).get("allocation"));
    if (!value.trim() || Number(value) < 0) return;
    setSaving(true);
    setFormError("");
    try {
      await updateLeaveType(editing.id, { annual_allocation: value });
      setEditing(null);
      setSuccess("Leave allocation updated.");
      await load();
    } catch (caught) {
      setFormError(messageFrom(caught, "Unable to update leave allocation."));
    } finally {
      setSaving(false);
    }
  };
  const addHoliday = async () => { if (!holidayDate || !holidayName.trim()) return; try { await createHoliday({ date: holidayDate, name: holidayName.trim() }); setHolidayDate(""); setHolidayName(""); setSuccess("Holiday added."); await load(); } catch (caught) { setError(messageFrom(caught, "Unable to create holiday.")); } };
  return <section className="hrms-page">
    <HrmsHeader title="Leave & Holidays" />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {success && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
    <HrmsTable title="Leave requests" loading={!loaded && !error} error={error}
      empty={!requests.length && "No leave requests match this filter."}
      controls={<label>Status <select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All</option><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="cancelled">Cancelled</option></select></label>}>
      <thead><tr><th>Employee</th><th>Leave type</th><th>Dates</th><th>Duration</th><th>Status</th></tr></thead><PaginatedRows><tbody>{requests.map((item) => <tr key={item.id} {...linkedRowProps(item.id, linkedId)}><td>{item.employee_name}</td><td>{item.leave_type_name}</td><td>{item.start_date} – {item.end_date}</td><td>{item.duration}</td><td><StatusBadge status={item.status} /></td></tr>)}</tbody></PaginatedRows>
    </HrmsTable>
    <div className="hrms-widgets">
      {hasPermission("hrms.leave.manage") && <section className="hrms-card">
        <h2>Leave types</h2>
        <form className="hrms-toolbar" onSubmit={(event) => { event.preventDefault(); void addType(); }}>
          <label>Leave type name<input value={typeName} onChange={(event) => setTypeName(event.target.value)} required /></label>
          <label className="hrms-compact-field">Annual days<input value={typeAllocation} onChange={(event) => setTypeAllocation(event.target.value)} type="number" min="0" step="0.5" required /></label>
          <button className="hrms-primary">Add type</button>
        </form>
        <ul className="hrms-list">{types.map((item) => <li key={item.id}>
          <span>{item.name} · {item.annual_allocation} days</span>
          <button type="button" onClick={() => { setFormError(""); setEditing(item); }}>Edit allocation</button>
        </li>)}</ul>
        {loaded && !types.length && <HrmsFeedback>No leave types yet.</HrmsFeedback>}
      </section>}
      {hasPermission("hrms.holiday.manage") && <section className="hrms-card">
        <h2>Company holidays</h2>
        <form className="hrms-toolbar" onSubmit={(event) => { event.preventDefault(); void addHoliday(); }}>
          <label>Holiday name<input value={holidayName} onChange={(event) => setHolidayName(event.target.value)} required /></label>
          <label>Date<input type="date" value={holidayDate} onChange={(event) => setHolidayDate(event.target.value)} required /></label>
          <button className="hrms-primary">Add holiday</button>
        </form>
        {canViewHolidays && <ul className="hrms-list">{holidays.map((item) => <li key={item.id}><span>{item.name}</span><time dateTime={item.date}>{item.date}</time></li>)}</ul>}
        {canViewHolidays && loaded && !holidays.length && <HrmsFeedback>No company holidays yet.</HrmsFeedback>}
      </section>}
    </div>
    {editing && <FormDialog title="Edit annual leave allocation" onClose={() => { if (!saving) setEditing(null); }}>
      <form className="hrms-form" onSubmit={editAllocation}>
        <p>{editing.name}</p>
        {formError && <HrmsFeedback kind="error">{formError}</HrmsFeedback>}
        <label>Annual days<input name="allocation" type="number" min="0" step="any" defaultValue={editing.annual_allocation} required /></label>
        <div className="hrms-actions">
          <button type="button" disabled={saving} onClick={() => setEditing(null)}>Cancel</button>
          <button className="hrms-primary" disabled={saving}>{saving ? "Saving…" : "Save allocation"}</button>
        </div>
      </form>
    </FormDialog>}
  <Pagination page={historyPage} count={historyCount} onChange={setHistoryPage} label="History" />
</section>;
}
