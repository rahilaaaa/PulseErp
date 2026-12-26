import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { checkIn, checkOut, getHrmsDashboard } from "../api";
import type { HrmsDashboard, HrmsSummary } from "../types";
import { useAuth } from "../../auth/useAuth";
import { usePermissions } from "../../authorization/usePermissions";
import { HrmsFeedback, HrmsHeader, Metrics, StatusBadge } from "../components/HrmsUi";

function SummaryCard({ title, summary }: { title: string; summary: HrmsSummary }) {
  const metrics: Array<[keyof HrmsSummary, string]> = [
    ["total_active_employees", "Active employees"], ["present_employees", "Checked in today"],
    ["incomplete_attendance", "Open sessions started today"], ["pending_leave_requests", "Pending leave requests"],
    ["pending_leave_approvals", "Awaiting your approval"],
  ];
  return <section className="hrms-card">
    <h2>{title}</h2>
    <Metrics items={metrics.filter(([key]) => summary[key] !== undefined)
      .map(([key, label]) => ({ label, value: summary[key] }))} />
    {summary.pending_leave_approvals !== undefined && <div><Link to="/hrms/leave/approvals">Review leave approvals</Link></div>}
  </section>;
}

export default function HrmsDashboardPage({ embedded = false }: { embedded?: boolean }) {
  const { activeCompany } = useAuth();
  const { permissions, loading: permissionsLoading, hasPermission, hasAnyPermission } = usePermissions();
  const companyId = activeCompany?.id;
  const permissionKey = permissions.join("|");
  const [state, setState] = useState<{
    companyId: number;
    permissionKey: string;
    revision: number;
    result: { data: HrmsDashboard } | { error: string };
  } | null>(null);
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    if (!companyId || permissionsLoading) return () => controller.abort();
    void getHrmsDashboard(controller.signal).then(data => {
      if (!controller.signal.aborted) {
        if (data.company_id !== companyId) throw new Error("Company changed");
        setState({ companyId, permissionKey, revision, result: { data } });
      }
    }).catch(() => {
      if (!controller.signal.aborted) {
        setState({ companyId, permissionKey, revision, result: { error: "Unable to load HRMS information. Access may have changed." } });
      }
    });
    return () => controller.abort();
  }, [companyId, permissionKey, permissionsLoading, revision]);

  async function recordAttendance(action: "in" | "out") {
    setActionError("");
    setBusy(true);
    try { await (action === "in" ? checkIn() : checkOut()); setRevision(value => value + 1); }
    catch { setActionError("Unable to record attendance. Refresh to check your current status."); }
    finally { setBusy(false); }
  }

  const result = state?.companyId === companyId && state?.permissionKey === permissionKey &&
    state.revision === revision && !permissionsLoading ? state.result : null;
  const dashboard = result && "data" in result ? result.data : null;
  const error = result && "error" in result ? result.error : "";
  const heading = embedded ? <h2>People & workplace</h2> : <HrmsHeader title="Overview" description={dashboard ? "Workspace time zone · " + dashboard.timezone : undefined} />;
  if (!dashboard || permissionsLoading) return <section className="hrms-page">
    {heading}
    {error ? <div className="hrms-card">
      <HrmsFeedback kind="error">{error}</HrmsFeedback>
      <div><button onClick={() => setRevision(value => value + 1)}>Retry</button></div>
    </div> : <HrmsFeedback kind="loading">Loading HRMS overview…</HrmsFeedback>}
  </section>;
  const { widgets } = dashboard;
  const attendance = widgets.attendance?.record;
  return <section className={embedded ? "hrms-page hrms-embedded" : "hrms-page"}>
    {heading}
    {actionError && <HrmsFeedback kind="error">{actionError}</HrmsFeedback>}
    <div className="hrms-widgets">
    {widgets.hr && <SummaryCard title="Company HR overview" summary={widgets.hr} />}
    {widgets.team && <SummaryCard title="My direct reports" summary={widgets.team} />}
    {widgets.profile && <div className="hrms-card"><h2>{widgets.profile.name}</h2><div className="hrms-profile">
      <p><strong>Employee ID</strong>{widgets.profile.employee_number}</p><p><strong>Department</strong>{widgets.profile.department || "—"}</p>
      <p><strong>Designation</strong>{widgets.profile.designation || "—"}</p><p><strong>Status</strong><span><StatusBadge status={widgets.profile.employment_status} /></span></p>
    </div>{hasAnyPermission(["hrms.employee.view_all", "hrms.employee.view"]) && <div><Link to={"/hrms/employees/" + widgets.profile.id}>My profile</Link></div>}</div>}
    {widgets.attendance && <div className="hrms-card"><h2>My attendance</h2>
      {widgets.attendance.can_view && <><p>{attendance ? `${attendance.check_out_at ? "Checked out" : "Checked in"} · ${new Date(attendance.check_in_at).toLocaleString(undefined, { timeZone: dashboard.timezone })}` : "Not checked in today"}</p>
      <p>Completed session time today: {Math.floor(widgets.attendance.worked_duration_seconds / 3600)}h {Math.floor(widgets.attendance.worked_duration_seconds % 3600 / 60)}m</p></>}
      <div className="hrms-actions">
        {widgets.attendance.can_check_in && hasPermission("hrms.attendance.check_in") && <button className="hrms-primary" disabled={busy} onClick={() => void recordAttendance("in")}>Check in</button>}
        {widgets.attendance.can_check_out && hasPermission("hrms.attendance.check_out") && <button disabled={busy} onClick={() => void recordAttendance("out")}>Check out</button>}
        {widgets.attendance.can_view && <Link to="/hrms/attendance">Attendance history</Link>}
        {!widgets.attendance.can_view && !widgets.attendance.can_check_in && !widgets.attendance.can_check_out && <p>No attendance action is available right now.</p>}
      </div>
    </div>}
    {widgets.leave && <div className="hrms-card"><h2>My leave</h2>
      {widgets.leave.balances.length ? <div className="hrms-table-scroll" role="region" aria-label="My leave balances" tabIndex={0}><table aria-label="My leave balances"><thead><tr><th>Type</th><th>Available</th><th>Pending</th></tr></thead><tbody>
        {widgets.leave.balances.map(balance => <tr key={balance.leave_type}><td>{balance.leave_type_name}</td><td>{balance.available_days}</td><td>{balance.pending_days}</td></tr>)}
      </tbody></table></div> : <HrmsFeedback>No active leave types.</HrmsFeedback>}
      <h3>Recent requests</h3>{widgets.leave.recent_requests.length ? <ul className="hrms-list">{widgets.leave.recent_requests.map(request => <li key={request.id}><span>{request.leave_type_name} · {request.start_date} – {request.end_date}</span><StatusBadge status={request.status} /></li>)}</ul> : <HrmsFeedback>No leave requests.</HrmsFeedback>}
      <Link to="/hrms/leave">{widgets.leave.can_request ? "Apply for leave / view history" : "Leave history"}</Link>
    </div>}
    {!widgets.leave && hasPermission("hrms.leave.request") && <div className="hrms-card"><h2>Leave</h2>
      <p>Submit a leave request for your own employee record.</p>
      <div><Link to="/hrms/leave/request">Request leave</Link></div>
    </div>}
    {widgets.holidays && <div className="hrms-card"><h2>Upcoming holidays</h2>{widgets.holidays.length ? <ul className="hrms-list">{widgets.holidays.map(holiday => <li key={holiday.id}>{holiday.date} — {holiday.name}</li>)}</ul> : <HrmsFeedback>No upcoming holidays.</HrmsFeedback>}</div>}
    </div>
    {!dashboard.has_active_employee && hasAnyPermission(["hrms.employee.view_own", "hrms.employee.view", "hrms.attendance.view_own", "hrms.attendance.view", "hrms.attendance.check_in", "hrms.attendance.check_out", "hrms.leave.view_own", "hrms.leave.view", "hrms.leave.request"]) && <div className="hrms-card"><p>No active employee record is linked to your membership. Personal attendance and leave information will appear after your company links one.</p></div>}
    {!Object.keys(widgets).length && dashboard.has_active_employee && <div className="hrms-card"><p>No HRMS information is available for your current permissions.</p></div>}
  </section>;
}
