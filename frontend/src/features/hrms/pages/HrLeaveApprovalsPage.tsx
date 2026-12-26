import Pagination from "../../../shared/components/Pagination";
import { useCallback, useEffect, useState } from "react";
import { decideLeaveRequest, getLeaveApprovals, getLeaveApprovalSummary } from "../api";
import type { LeaveApprovalItem, LeaveApprovalSummary } from "../types";
import FormDialog from "../../../shared/components/FormDialog";
import { HrmsFeedback, HrmsHeader, HrmsTable, Metrics } from "../components/HrmsUi";
import { linkedRowProps, useLinkedRecord } from "../useLinkedRecord";

const EMPTY_SUMMARY: LeaveApprovalSummary = { pending: 0, approved: 0, rejected: 0 };

const messageFrom = (caught: unknown, fallback: string) => {
  const status = (caught as { response?: { status?: number } }).response?.status;
  if (status === 403) return "You no longer have permission to decide leave requests.";
  const data = (caught as { response?: { data?: unknown } }).response?.data;
  if (!data || typeof data !== "object") return fallback;
  return Object.entries(data as Record<string, unknown>)
    .map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`)
    .join(" ") || fallback;
};

// Decision-only approvals: uses the decision-scoped list and summary (hrms.leave.decide).
// It never reads general leave history or per-employee balances, and every decision refetches the list.
export default function HrLeaveApprovalsPage() {
  const [historyPage, setHistoryPage] = useState(1);
  const [historyCount, setHistoryCount] = useState(0);

  const [summary, setSummary] = useState<LeaveApprovalSummary>(EMPTY_SUMMARY);
  const [pending, setPending] = useState<LeaveApprovalItem[]>([]);
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [success, setSuccess] = useState("");
  const [decisionError, setDecisionError] = useState("");
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const linkedId = useLinkedRecord("request", loaded);

  const load = useCallback((isCurrent: () => boolean = () => true) =>
    Promise.all([getLeaveApprovalSummary(), getLeaveApprovals({ status: "pending", page: String(historyPage) })])
      .then(([counts, page]) => {
        if (!isCurrent()) return;
        setSummary(counts);
        setPending(page.results); setHistoryCount(page.count);
        setError("");
      })
      .catch((caught: unknown) => {
        if (!isCurrent()) return;
        setPending([]);
        setError(messageFrom(caught, "Unable to load leave approvals."));
      })
      .finally(() => { if (isCurrent()) setLoaded(true); }), [historyPage]);

  useEffect(() => {
    let active = true;
    void load(() => active);
    return () => { active = false; };
  }, [load]);

  const decide = async (item: LeaveApprovalItem, action: "approve" | "reject") => {
    if (busyId !== null) return;
    const trimmed = reason.trim();
    if (action === "reject" && !trimmed) {
      setDecisionError("A reason is required to reject a leave request.");
      return;
    }
    setError("");
    setDecisionError("");
    setSuccess("");
    setBusyId(item.id);
    try {
      await decideLeaveRequest(item.id, action, action === "reject" ? trimmed : undefined);
      setSuccess(action === "approve" ? "Leave request approved." : "Leave request rejected.");
      setRejectingId(null);
      setReason("");
      await load();
    } catch (caught) {
      const message = messageFrom(caught, "Unable to decide this request.");
      if (action === "reject") setDecisionError(message);
      else setError(message);
      await load();
    } finally {
      setBusyId(null);
    }
  };

  const rejecting = pending.find((item) => item.id === rejectingId);

  return (
    <section className="hrms-page">
      <HrmsHeader title="Leave Approvals" />
      {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
      {success && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
      {loaded && linkedId !== null && !pending.some((item) => item.id === linkedId) && (
        <p className="hrms-note">That leave request is no longer waiting for approval. It was already decided or withdrawn.</p>
      )}

      {loaded && <div className="hrms-card">
        <Metrics items={[
          { label: "Pending", value: summary.pending },
          { label: "Approved", value: summary.approved },
          { label: "Rejected", value: summary.rejected },
        ]} />
      </div>}
      <HrmsTable title="Pending requests" loading={!loaded && !error} error={error}
        empty={!pending.length && "No leave requests are waiting for approval."}>
        <thead>
          <tr>
            <th>Employee</th>
            <th>Leave type</th>
            <th>Dates</th>
            <th>Days</th>
            <th>Available balance</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {pending.map((item) => (
            <tr key={item.id} {...linkedRowProps(item.id, linkedId)}>
              <td>{item.employee_name}</td>
              <td>{item.leave_type_name}</td>
              <td>{item.start_date} – {item.end_date}</td>
              <td>{item.duration}</td>
              <td>{item.available_days ?? "—"}</td>
              <td><div className="hrms-actions">
                <button className="hrms-primary" disabled={busyId !== null} onClick={() => void decide(item, "approve")}>Approve</button>
                <button disabled={busyId !== null} onClick={() => { setRejectingId(item.id); setReason(""); setDecisionError(""); }}>Reject</button>
              </div></td>
            </tr>
          ))}
        </tbody>
      </HrmsTable>
      {rejecting && <FormDialog title="Reject leave request" onClose={() => { if (busyId === null) setRejectingId(null); }}>
        <form className="hrms-form" onSubmit={(event) => { event.preventDefault(); void decide(rejecting, "reject"); }}>
          <p>{rejecting.employee_name} · {rejecting.leave_type_name}</p>
          {decisionError && <HrmsFeedback kind="error">{decisionError}</HrmsFeedback>}
          <label>Reason for rejection<textarea value={reason} onChange={(event) => setReason(event.target.value)} required /></label>
          <div className="hrms-actions">
            <button type="button" disabled={busyId !== null} onClick={() => setRejectingId(null)}>Cancel</button>
            <button className="hrms-primary" disabled={busyId !== null || !reason.trim()}>Confirm rejection</button>
          </div>
        </form>
      </FormDialog>}
    <Pagination page={historyPage} count={historyCount} onChange={setHistoryPage} label="History" />
</section>
  );
}
