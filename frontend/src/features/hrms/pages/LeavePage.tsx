import Pagination from "../../../shared/components/Pagination";
import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useCallback, useEffect, useState } from "react";
import { cancelLeaveRequest, getLeaveReportingManagers, getLeaveRequests, getLeaveTypes, getMyEmployee, getMyLeaveBalances } from "../api";
import type { LeaveBalance, LeaveReportingManager, LeaveRequest, LeaveType } from "../types";
import { HrmsFeedback, HrmsHeader, HrmsTable, StatusBadge } from "../components/HrmsUi";
import LeaveRequestForm from "../components/LeaveRequestForm";
import { messageFrom } from "../errors";
import { linkedRowProps, useLinkedRecord } from "../useLinkedRecord";
import { usePermissions } from "../../authorization/usePermissions";

const NO_EMPLOYEE_MESSAGE = "No employee record is linked to your membership. Ask HR to link you before applying for leave.";

// Personal leave page: own balances and own requests. Request controls appear only with hrms.leave.request.
export default function LeavePage() {
  const [historyPage, setHistoryPage] = useState(1);
  const [historyCount, setHistoryCount] = useState(0);

  const { hasPermission } = usePermissions();
  const canRequest = hasPermission("hrms.leave.request");
  const [types, setTypes] = useState<LeaveType[]>([]);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [managers, setManagers] = useState<LeaveReportingManager[]>([]);
  const [defaultManagerId, setDefaultManagerId] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [applying, setApplying] = useState(false);
  const linkedId = useLinkedRecord("request", loaded);

  const load = useCallback((isCurrent: () => boolean = () => true) =>
    Promise.allSettled([getLeaveTypes(), getMyLeaveBalances(), getLeaveRequests({ self: "true", page: String(historyPage) })])
      .then(([typesResult, balancesResult, requestsResult]) => {
        if (!isCurrent()) return;
        setError("");
        if (typesResult.status === "fulfilled") setTypes(typesResult.value);
        if (balancesResult.status === "fulfilled") setBalances(balancesResult.value);
        if (requestsResult.status === "fulfilled") { setRequests(requestsResult.value.results); setHistoryCount(requestsResult.value.count); }
        setLoaded(true);
        const failed = [balancesResult, requestsResult].find((result) => result.status === "rejected");
        if (failed?.status === "rejected") {
          const status = (failed.reason as { response?: { status?: number } }).response?.status;
          setError(status === 404 ? NO_EMPLOYEE_MESSAGE : messageFrom(failed.reason, "Unable to load your leave information."));
        }
      }), [historyPage]);
  useEffect(() => {
    let active = true;
    void load(() => active);
    return () => { active = false; };
  }, [load]);

  // Pre-fill the manager from the employee's profile; the employee can change it for this request only.
  useEffect(() => {
    if (!canRequest) return;
    void Promise.allSettled([getMyEmployee(), getLeaveReportingManagers()]).then(([profile, choices]) => {
      if (choices.status === "fulfilled") setManagers(choices.value);
      if (profile.status === "fulfilled" && profile.value.reporting_manager) setDefaultManagerId(String(profile.value.reporting_manager));
    });
  }, [canRequest]);

  return <section className="hrms-page">
    <HrmsHeader title="My Leave" actions={canRequest && loaded ?
      <button className="hrms-primary" disabled={Boolean(error) || !balances.length} onClick={() => { setSuccess(""); setApplying(true); }}>Apply for leave</button> : undefined} />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {success && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
    <HrmsTable title="Available balances" loading={!loaded} error={error} empty={!balances.length && "No leave balance is available yet."}>
      <thead><tr><th>Leave type</th><th>Allocated</th><th>Used</th><th>Pending</th><th>Available</th></tr></thead><PaginatedRows><tbody>{balances.map((item) => <tr key={item.id}><td>{item.leave_type_name}</td><td>{item.allocated_days}</td><td>{item.used_days}</td><td>{item.pending_days}</td><td>{item.available_days}</td></tr>)}</tbody></PaginatedRows>
    </HrmsTable>
    {applying && canRequest && <LeaveRequestForm
      types={types}
      managers={managers}
      defaultManagerId={defaultManagerId}
      allowHalfDay
      allowPastRequests
      disabled={Boolean(error) || !balances.length}
      onSubmitted={async () => { setApplying(false); setSuccess("Leave request submitted."); await load(); }}
      onClose={() => setApplying(false)}
    />}
    <HrmsTable title="My requests" loading={!loaded} error={error} empty={!requests.length && "No leave requests yet."}>
      <thead><tr><th>Type</th><th>Dates</th><th>Duration</th><th>Status</th><th>Comment</th><th>Actions</th></tr></thead><PaginatedRows><tbody>{requests.map((item) => <tr key={item.id} {...linkedRowProps(item.id, linkedId)}><td>{item.leave_type_name}</td><td>{item.start_date} – {item.end_date}</td><td>{item.duration}</td><td><StatusBadge status={item.status} /></td><td>{item.decision_comment || "—"}</td><td>{item.status === "pending" && (canRequest || hasPermission("hrms.leave.manage")) && <button onClick={() => void cancelLeaveRequest(item.id).then(() => load()).catch((caught) => setError(messageFrom(caught, "Unable to cancel request.")))}>Cancel</button>}</td></tr>)}</tbody></PaginatedRows>
    </HrmsTable>
  <Pagination page={historyPage} count={historyCount} onChange={setHistoryPage} label="History" />
</section>;
}
