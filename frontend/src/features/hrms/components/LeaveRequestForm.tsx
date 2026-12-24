import { useState } from "react";
import type { FormEvent } from "react";
import FormDialog from "../../../shared/components/FormDialog";
import { createLeaveRequest } from "../api";
import type { LeaveReportingManager } from "../types";
import { HrmsFeedback } from "./HrmsUi";
import { messageFrom } from "../errors";

export interface LeaveRequestFormProps {
  types: Array<{ id: number; name: string }>;
  managers: LeaveReportingManager[];
  defaultManagerId: string;
  allowHalfDay: boolean;
  allowPastRequests: boolean;
  disabled?: boolean;
  onSubmitted: () => Promise<void> | void;
  // When given, the form opens in a dialog and this closes it.
  onClose?: () => void;
}

// Local calendar date as YYYY-MM-DD, used only for a client-side hint; the server validates.
function localToday() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

export default function LeaveRequestForm({ types, managers, defaultManagerId, allowHalfDay, allowPastRequests, disabled = false, onSubmitted, onClose }: LeaveRequestFormProps) {
  const [managerId, setManagerId] = useState(defaultManagerId);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [halfDay, setHalfDay] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy || disabled) return;
    setError("");
    setSuccess("");
    const form = event.currentTarget;
    const data = new FormData(form);
    const startDate = String(data.get("start_date") ?? "");
    const endDate = String(data.get("end_date") ?? "");
    const reason = String(data.get("reason") ?? "").trim();
    const isHalfDay = allowHalfDay && data.get("is_half_day") === "on";

    if (!data.get("leave_type_id")) return setError("Choose a leave type.");
    if (!startDate || !endDate) return setError("Enter both a start date and an end date.");
    if (endDate < startDate) return setError("The end date cannot be before the start date.");
    if (!allowPastRequests && startDate < localToday()) return setError("Leave cannot be requested for a past date.");
    if (!reason) return setError("Enter a reason for the leave request.");
    if (!managerId) return setError("Choose a reporting manager.");

    setBusy(true);
    try {
      await createLeaveRequest({
        leave_type_id: Number(data.get("leave_type_id")),
        start_date: startDate,
        end_date: endDate,
        is_half_day: isHalfDay,
        half_day_period: isHalfDay ? String(data.get("half_day_period") || "morning") : "",
        reason,
        reporting_manager_id: Number(managerId),
      });
      setSuccess("Leave request submitted.");
      form.reset();
      setHalfDay(false);
      setManagerId(defaultManagerId);
      await onSubmitted();
    } catch (caught) {
      setError(messageFrom(caught, "Unable to submit leave request."));
    } finally {
      setBusy(false);
    }
  };

  const form = <>
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {success && !onClose && <HrmsFeedback kind="success">{success}</HrmsFeedback>}
    <form className="hrms-form" onSubmit={submit} aria-label="Leave request form">
      <div className="hrms-two">
        <label>Leave type<select name="leave_type_id" required disabled={disabled}><option value="">Select</option>{types.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Reporting manager<select name="reporting_manager_id" value={managerId} onChange={(event) => setManagerId(event.target.value)} required disabled={disabled}><option value="">Select</option>{managers.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      </div>
      <div className="hrms-two">
        <label>Start date<input name="start_date" type="date" required disabled={disabled} /></label>
        <label>End date<input name="end_date" type="date" required disabled={disabled} /></label>
      </div>
      {allowHalfDay && <div className="hrms-half-day">
        <label className="hrms-checkbox"><input name="is_half_day" type="checkbox" checked={halfDay} onChange={(event) => setHalfDay(event.target.checked)} disabled={disabled} /> Half day</label>
        {halfDay && <label>Half-day period<select name="half_day_period" disabled={disabled}><option value="morning">Morning</option><option value="afternoon">Afternoon</option></select></label>}
      </div>}
      <label>Reason<textarea name="reason" required disabled={disabled} /></label>
      <div className="hrms-actions">
        {onClose && <button type="button" onClick={onClose} disabled={busy}>Cancel</button>}
        <button className="hrms-primary" disabled={busy || disabled}>{busy ? "Submitting…" : "Submit request"}</button>
      </div>
    </form>
  </>;

  if (onClose) return <FormDialog title="Apply for leave" busy={busy} onClose={onClose}>{form}</FormDialog>;
  return <section className="hrms-card hrms-leave-form">
    <h2>Apply for leave</h2>
    {form}
  </section>;
}
