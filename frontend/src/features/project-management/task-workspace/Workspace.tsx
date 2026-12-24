import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import PageHeader from "../../../shared/components/PageHeader";
import { useAuth } from "../../auth/AuthContext";
import { usePermissions } from "../../authorization/PermissionContext";
import { cancelTask, reopenTask, startTask } from "../api";
import { commentEntry, hasMoreMenu, resolveTab, sectionNames, visibleTabs, workLabel } from "./access";
import { base, dateTime, day, decisionName, failure, taskPath, useRead, type Detail, type Summary } from "./client";
import { CommentRow, Dialog, Loading, ReviewDialog, ReviewOverlay, SubmissionBody, VersionRow } from "./shared";
import { EditTaskDialog, PolicyDialog, CommentDialog } from "./forms";
import { Requirements, SubmitWorkDialog } from "./SubmitWorkDialog";
import { History } from "./History";
import "../project-management.css";
import "./workspace.css";

type Overlay = "edit" | "comment" | "submit" | "cancel" | "review" | "policy";
const statuses = { todo: "To do", in_progress: "In progress", in_review: "In review", completed: "Completed", cancelled: "Cancelled" };
const priorities = { low: "Low", medium: "Medium", high: "High", urgent: "Urgent" };
const confirmations: Record<Overlay, string> = {
  edit: "Task updated.", comment: "Comment posted.", submit: "Work submitted.", cancel: "Task cancelled.",
  review: "Decision recorded.", policy: "Submission policy assigned.",
};

export default function TaskDetailsPage() {
  const { taskId = "", submissionId } = useParams();
  const { activeCompany, user } = useAuth();
  const { permissions, loading } = usePermissions();
  // Remount on identity or grant changes so no previous user's data, dialog or blob survives.
  const key = JSON.stringify([activeCompany?.id, user?.id, taskId, submissionId, permissions]);
  if (loading || !activeCompany || !user) return null;
  return <Workspace key={key} id={taskId} submissionId={submissionId} />;
}

function Workspace({ id, submissionId }: { id: string; submissionId?: string }) {
  const read = useRead<Summary>(base(id));
  const [params] = useSearchParams();
  const [overlay, setOverlay] = useState<Overlay>();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [generation, setGeneration] = useState(0);
  const { hasPermission } = usePermissions();
  const summary = read.data;
  const refresh = read.refresh;
  useEffect(() => {
    function recheck() { if (!overlay && !busy && !document.querySelector("dialog[open]")) refresh(); }
    window.addEventListener("focus", recheck);
    return () => window.removeEventListener("focus", recheck);
  }, [refresh, overlay, busy]);
  if (!summary) return <section className="pm-page tw"><Loading {...read} /></section>;
  const { task, actions } = summary;
  const path = taskPath(task.id);
  if (submissionId) {
    if (!/^[1-9]\d*$/.test(submissionId)) return <section className="pm-page tw"><Link to={path}>Return to task</Link></section>;
    return <SubmissionDetailsPage summary={summary} id={submissionId} refresh={refresh} />;
  }
  const tab = params.get("tab") || "overview";
  const section = resolveTab(tab, actions);
  if (section === "unknown") return <Navigate replace to={path} />;

  function close() {
    if (overlay === "submit") { setGeneration(n => n + 1); refresh(); }
    setOverlay(undefined); setError("");
  }
  function done(text = overlay ? confirmations[overlay] : "Task updated.") {
    setMessage(text); setError(""); setOverlay(undefined);
    setGeneration(n => n + 1); refresh();
  }
  async function transition(action: typeof startTask, text: string) {
    if (busy) return;
    setBusy(true); setError(""); setMessage("");
    try { await action(id); done(text); }
    catch (e) { setError(failure(e)); }
    finally { setBusy(false); }
  }
  function open(next: Overlay) { setMessage(""); setOverlay(next); }
  const props = { summary, close, done: (text?: string) => done(text) };
  const crumbs = [];
  if (hasPermission("project_management.tasks.view_own")) crumbs.push({ label: "My Tasks", to: "/projects/my-tasks" });
  if (actions.project) crumbs.push({ label: task.project_name, to: "/projects/list/" + task.project_id });
  const work = workLabel(actions, summary.latest?.decision);
  const comment = commentEntry(actions, tab);
  return <section className="pm-page tw">
    <div className="tw-head">
      <PageHeader title={task.title} breadcrumbs={crumbs} description={<span className="tw-summary">
        <span className={"pm-status pm-status-" + task.status}>{statuses[task.status]}</span>
        <span>{priorities[task.priority] ?? task.priority} priority</span>
        <span>Due {day(task.due_date)}</span>
        <span className="tw-code">{task.code}</span>
      </span>} actions={<>
        {summary.pending && <button className="pm-primary" onClick={() => open("review")}>Review work</button>}
        {actions.start && <button className={summary.pending ? "pm-secondary" : "pm-primary"} disabled={busy}
          onClick={() => void transition(startTask, "Task started.")}>Start task</button>}
        {work && <button className={summary.pending || actions.start ? "pm-secondary" : "pm-primary"}
          onClick={() => open("submit")}>{work}</button>}
        {(actions.edit || actions.assignee || actions.reviewer) &&
          <button className="pm-secondary" onClick={() => open("edit")}>Edit task</button>}
        {hasMoreMenu(actions, tab) && <details className="tw-more" key={tab + overlay}>
          <summary className="pm-secondary">More</summary>
          <div className="tw-options">
            {comment === "more" && <button onClick={() => open("comment")}>New comment</button>}
            {actions.policy && <button onClick={() => open("policy")}>Assign submission policy</button>}
            {actions.reopen && <button disabled={busy} onClick={() => void transition(reopenTask, "Task reopened.")}>Reopen task</button>}
            {actions.cancel && <button className="tw-danger" onClick={() => open("cancel")}>Cancel task</button>}
          </div>
        </details>}
      </>} />
      <nav aria-label="Task sections" className="tw-tabs">
        {visibleTabs(actions).map(value =>
          <Link key={value} to={value === "overview" ? path : path + "?tab=" + value}
            aria-current={tab === value ? "page" : undefined}>{sectionNames[value]}</Link>)}
      </nav>
    </div>
    <div aria-live="polite" className="tw-live">{message && <p className="tw-notice">{message}</p>}</div>
    {error && !overlay && <p className="pm-error" role="alert">{error}</p>}
    {section === "overview" ? <Overview summary={summary} />
      : section === "forbidden" ? <div className="pm-empty" role="alert">
        <h2>This section is not available</h2>
        <p>Your access does not include {sectionNames[tab as keyof typeof sectionNames]?.toLowerCase() ?? "this section"} for this task.</p>
        <Link to={path}>Return to overview</Link>
      </div>
      : <History key={section} section={section} taskId={id} generation={generation}
        resume={actions.work ? () => open("submit") : undefined} changed={() => done()}
        compose={comment === "toolbar" ? () => open("comment") : undefined}
        canComment={actions.comments} files={actions.files} />}
    {overlay === "edit" && <EditTaskDialog {...props} />}
    {overlay === "policy" && <PolicyDialog {...props} />}
    {overlay === "comment" && <CommentDialog {...props} />}
    {overlay === "submit" && <SubmitWorkDialog {...props} />}
    {overlay === "review" && summary.pending &&
      <ReviewOverlay taskId={id} id={summary.pending} close={close} done={() => done()} />}
    {overlay === "cancel" && <Dialog title="Cancel this task?" close={close} busy={busy}>
      <p><strong>{task.title}</strong> · {task.code}</p>
      <p>The task stops accepting work. A user with reopen access can return it to To do.</p>
      {error && <p className="pm-error" role="alert">{error}</p>}
      <footer className="tw-footer">
        <button autoFocus className="pm-secondary" disabled={busy} onClick={close}>Keep task</button>
        <button className="pm-secondary erp-danger" disabled={busy}
          onClick={() => void transition(cancelTask, "Task cancelled.")}>Cancel task</button>
      </footer>
    </Dialog>}
  </section>;
}

function Overview({ summary }: { summary: Summary }) {
  const { task, latest, decision, recent } = summary;
  const [expanded, setExpanded] = useState(false);
  const long = task.description.length > 420 || task.description.split("\n").length > 6;
  const review = task.submission_policy_snapshot.review_required;
  return <div className="tw-overview">
    <div className="tw-column">
      <section className="pm-panel">
        <h2>Description</h2>
        <p id="tw-description" className={"tw-text" + (long && !expanded ? " tw-clamp" : "")}>
          {task.description || <span className="tw-muted">No description</span>}</p>
        {long && <button className="pm-link-button" aria-expanded={expanded} aria-controls="tw-description"
          onClick={() => setExpanded(!expanded)}>{expanded ? "Show less" : "Show full description"}</button>}
      </section>
      <section className="pm-panel">
        <h2>Requirements</h2>
        <Requirements policy={task.submission_policy_snapshot} files={summary.actions.files} />
      </section>
      {latest !== undefined && <section className="pm-panel">
        <div className="tw-title"><h2>Latest submission</h2>{latest && <Link to="?tab=submissions">View all</Link>}</div>
        {latest ? <VersionRow row={latest} taskId={task.id} /> : <p className="tw-muted">No submitted work yet.</p>}
      </section>}
      {recent && <section className="pm-panel">
        <div className="tw-title"><h2>Recent comments</h2>{recent.length > 0 && <Link to="?tab=comments">View all</Link>}</div>
        {recent.length ? recent.map(row => <CommentRow key={row.id} comment={row} clamp />) : <p className="tw-muted">No comments yet.</p>}
      </section>}
    </div>
    <div className="tw-column">
      <section className="pm-panel"><h2>Task information</h2>
        <dl className="tw-facts">
          <dt>Assignee</dt><dd>{task.assignee_name || "Not assigned"}</dd>
          <dt>Assigned by</dt><dd>{task.assigned_by_name || "Not recorded"}</dd>
          <dt>Reviewer</dt><dd>{review ? task.reviewer_name || "Not assigned" : "Not required"}</dd>
          <dt>Project</dt><dd>{task.project_name}</dd>
          <dt>Start date</dt><dd>{task.start_date ? day(task.start_date) : "No start date"}</dd>
          <dt>Due date</dt><dd>{task.due_date ? day(task.due_date) : "No due date"}</dd>
          <dt>Created</dt><dd>{dateTime(task.created_at)}</dd>
          <dt>Updated</dt><dd>{dateTime(task.updated_at)}</dd>
        </dl>
      </section>
      {decision !== undefined && <section className="pm-panel">
        <div className="tw-title"><h2>Latest decision</h2>{decision && <Link to="?tab=reviews">View all</Link>}</div>
        {decision ? <>
          <p><span className={"tw-tag tw-" + decision.decision}>{decisionName(decision.decision!)}</span>{" "}
            <small className="tw-meta">Version {decision.version} · {decision.reviewer || "Former member"}</small></p>
          {decision.excerpt && <p className="tw-text tw-clamp">{decision.excerpt}</p>}
          <Link to={"?tab=reviews&detail=" + decision.id}>View review</Link>
        </> : <p className="tw-muted">No decisions yet.</p>}
      </section>}
    </div>
  </div>;
}

function SubmissionDetailsPage({ summary, id, refresh }: { summary: Summary; id: string; refresh: () => void }) {
  const read = useRead<Detail>(base(summary.task.id) + "submissions/" + id + "/");
  const [review, setReview] = useState(false);
  const [message, setMessage] = useState("");
  const location = useLocation();
  const navigate = useNavigate();
  const row = read.data;
  const path = taskPath(summary.task.id);
  function back() {
    if (location.state?.origin) navigate(-1);
    else navigate(path + (summary.actions.submissions ? "?tab=submissions" : ""));
  }
  return <section className="pm-page tw">
    <button className="pm-link-button tw-back" onClick={back}>← Back to task</button>
    {!row ? <Loading {...read} /> : <>
      <PageHeader title={"Version " + row.version + " · " + summary.task.title}
        breadcrumbs={[{ label: summary.task.code, to: path }]}
        description={<span className="tw-summary">
          <span className="tw-tag">{row.review ? decisionName(row.review.decision) : row.status === "draft" ? "Draft" : "Submitted"}</span>
          <span>{row.submitter || "Former member"}</span>
          <span>{row.submitted_at ? dateTime(row.submitted_at) : "Not submitted"}</span>
        </span>}
        actions={row.can_decide && <button className="pm-primary" onClick={() => setReview(true)}>Review work</button>} />
      <div aria-live="polite" className="tw-live">{message && <p className="tw-notice">{message}</p>}</div>
      <div className="tw-overview">
        <section className="pm-panel"><h2>Submitted work</h2><SubmissionBody row={row} /></section>
        <section className="pm-panel"><h2>Review</h2>
          <dl className="tw-facts">
            <dt>Reviewer</dt><dd>{row.reviewer || (row.policy_snapshot.review_required ? "Not assigned" : "Not required")}</dd>
            {row.review && <><dt>Decision</dt><dd>{decisionName(row.review.decision)}</dd>
              <dt>Decided</dt><dd>{dateTime(row.review.decided_at)}</dd></>}
          </dl>
          {row.review?.feedback && <><h3>Feedback</h3><p className="tw-text">{row.review.feedback}</p></>}
          {!row.review && row.status === "submitted" && <p className="tw-muted">Awaiting a decision.</p>}
          {summary.actions.reviews && <Link to={path + "?tab=reviews"}>Review history</Link>}
        </section>
      </div>
      {review && <ReviewDialog row={row} close={() => setReview(false)}
        done={() => { setReview(false); setMessage("Decision recorded."); read.refresh(); refresh(); }} />}
    </>}
  </section>;
}
