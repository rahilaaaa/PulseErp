import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useEffect, useState } from "react";
import { getLeaveReportingManagers, getLeaveRequestOptions } from "../api";
import type { LeaveReportingManager, LeaveRequestOptions } from "../types";
import LeaveRequestForm from "../components/LeaveRequestForm";
import { HrmsFeedback, HrmsHeader, HrmsTable } from "../components/HrmsUi";

// Action-only leave request page for users with hrms.leave.request and no leave read grant.
// It loads only the request options and reporting-manager choices, never leave history.
export default function RequestLeavePage() {
  const [options, setOptions] = useState<LeaveRequestOptions | null>(null);
  const [managers, setManagers] = useState<LeaveReportingManager[]>([]);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    void Promise.all([getLeaveRequestOptions(), getLeaveReportingManagers()])
      .then(([choices, reporting]) => {
        if (!active) return;
        setOptions(choices);
        setManagers(reporting);
        setLoaded(true);
      })
      .catch((caught: unknown) => {
        if (!active) return;
        const status = (caught as { response?: { status?: number } }).response?.status;
        setError(status === 404
          ? "No employee record is linked to your membership. Ask HR to link you before applying for leave."
          : status === 403
            ? "You no longer have permission to request leave."
            : "Unable to load leave request options.");
        setLoaded(true);
      });
    return () => { active = false; };
  }, [reloadKey]);

  const typeNames = new Map((options?.leave_types ?? []).map((item) => [item.id, item.name]));
  const balances = (options?.balances ?? []).map((item) => ({
    id: item.leave_type,
    name: typeNames.get(item.leave_type) ?? "Leave",
    available: item.available_days,
  }));

  return <section className="hrms-page">
    <HrmsHeader title="Request Leave" description="Submit a leave request for your own employee record." />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {!loaded && !error && <HrmsFeedback kind="loading">Loading leave request options…</HrmsFeedback>}
    {loaded && options && <>
      {!options.eligibility.can_request && <HrmsFeedback>Leave requests are not available for your employee record right now.</HrmsFeedback>}
      {options.leave_types.length === 0 && <HrmsFeedback>No active leave types are configured for this company.</HrmsFeedback>}
      <HrmsTable title="Your available balance" loading={false} error="" empty={!balances.length && "No leave balance is available yet."}>
        <thead><tr><th>Leave type</th><th>Available days</th></tr></thead>
        <PaginatedRows><tbody>{balances.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.available}</td></tr>)}</tbody></PaginatedRows>
      </HrmsTable>
      <LeaveRequestForm
        types={options.leave_types}
        managers={managers}
        defaultManagerId=""
        allowHalfDay={options.eligibility.allow_half_day}
        allowPastRequests={options.eligibility.allow_past_requests}
        disabled={!options.eligibility.can_request || options.leave_types.length === 0}
        onSubmitted={() => setReloadKey((value) => value + 1)}
      />
    </>}
    {loaded && !options && error && <div><button type="button" onClick={() => { setError(""); setReloadKey((value) => value + 1); }}>Retry</button></div>}
  </section>;
}
