import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useEffect, useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import FormDialog from "../../../shared/components/FormDialog";
import { usePermissions } from "../../authorization/usePermissions";
import { addProjectMember, archiveProject, changeProjectStatus, completeProject, createProjectTask, getApiErrorMessage, getEligibleProjectMembers, getProject, getProjectMembers, getProjectProgress, getProjectTasks, getSubmissionPolicies, removeProjectMember, updateProject } from "../api";
import { PAGINATION_PAGE_SIZE } from "../../../shared/config/pagination";
import { formatDay } from "../format";
import type { EligibleProjectMember, Project, ProjectMember, ProjectProgress, SubmissionPolicy, Task, TaskBrief, TaskSummary } from "../types";
import { Link } from "react-router-dom";
import "../project-management.css";

function isArchived(project: Project | undefined) {
  return project?.status === "archived";
}

function isClosedForMembers(project: Project | undefined) {
  return project?.status === "completed" || project?.status === "archived";
}

export default function ProjectDetailsPage() {
  const { projectId = "" } = useParams();
  const { hasPermission } = usePermissions();
  const [project, setProject] = useState<Project>();
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [eligible, setEligible] = useState<EligibleProjectMember[]>([]);
  const [memberCandidates, setMemberCandidates] = useState<EligibleProjectMember[]>([]);
  const [memberId, setMemberId] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showProjectDetails, setShowProjectDetails] = useState(false);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [taskSummary, setTaskSummary] = useState<TaskSummary>();
  const [taskError, setTaskError] = useState("");
  const [taskSaving, setTaskSaving] = useState(false);
  const [showTaskForm, setShowTaskForm] = useState(false);
  const [taskStatusFilter, setTaskStatusFilter] = useState("");
  const [taskPriorityFilter, setTaskPriorityFilter] = useState("");
  const [policies, setPolicies] = useState<SubmissionPolicy[]>([]);
  const [progress, setProgress] = useState<ProjectProgress>();
  const [progressError, setProgressError] = useState("");
  const [lifecycleBusy, setLifecycleBusy] = useState(false);
  const [confirming, setConfirming] = useState<"complete" | "archive" | null>(null);
  const canComplete = hasPermission("project_management.projects.complete");
  const canArchive = hasPermission("project_management.projects.archive");
  const canViewTasks = ["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"].some(hasPermission);
  const canCreateTasks = hasPermission("project_management.tasks.create") && hasPermission("project_management.tasks.assign") && (hasPermission("project_management.projects.manage_assigned") || hasPermission("project_management.projects.manage_all"));
  const canUpdate = (hasPermission("project_management.projects.update") || hasPermission("project_management.projects.manage_assigned")) && !isArchived(project);
  const canUpdateAll = hasPermission("project_management.projects.update") || hasPermission("project_management.projects.manage_all");
  const canManage = hasPermission("project_management.members.manage") && !isClosedForMembers(project);
  const canViewMembers = hasPermission("project_management.members.view");

  async function refreshProgress() {
    if (!canViewTasks) return;
    try { setProgress(await getProjectProgress(projectId)); setProgressError(""); }
    catch { setProgress(undefined); setProgressError("Progress could not be loaded."); }
  }

  async function runLifecycle(action: "complete" | "archive") {
    setLifecycleBusy(true); setError("");
    try {
      setProject(action === "complete" ? await completeProject(projectId) : await archiveProject(projectId));
      setConfirming(null);
      await refreshProgress();
    } catch (caught) {
      setError(getApiErrorMessage(caught, action === "complete"
        ? "The project could not be completed. Check that every task is finished and no submission is awaiting review."
        : "The project could not be archived. Only completed or cancelled projects can be archived."));
    } finally { setLifecycleBusy(false); }
  }

  async function refreshCandidates() {
    setMemberCandidates(await getEligibleProjectMembers(projectId));
  }

  async function refreshMembers() {
    if (canViewMembers) setMembers(await getProjectMembers(projectId));
  }

  useEffect(() => {
    if (!canViewTasks) return;
    let current = true;
    getProjectProgress(projectId)
      .then((result) => { if (current) { setProgress(result); setProgressError(""); } })
      .catch(() => { if (current) { setProgress(undefined); setProgressError("Progress could not be loaded."); } });
    return () => { current = false; };
  }, [projectId, canViewTasks]);

  useEffect(() => {
    let current = true;
    Promise.all([
      getProject(projectId),
      canViewMembers ? getProjectMembers(projectId) : Promise.resolve([]),
      canUpdate ? getEligibleProjectMembers(canUpdateAll ? undefined : projectId).catch(() => []) : Promise.resolve([]),
      canManage ? getEligibleProjectMembers(projectId).catch(() => []) : Promise.resolve([]),
      canViewTasks ? getProjectTasks(projectId, { page_size: String(PAGINATION_PAGE_SIZE) }).catch(() => null) : Promise.resolve(null),
      hasPermission("project_management.policies.assign") ? getSubmissionPolicies({ active: "true" }).catch(() => []) : Promise.resolve([]),
    ])
      .then(([value, projectMembers, choices, candidates, projectTaskResult, policyChoices]) => {
        if (current) { setProject(value); setMembers(projectMembers); setEligible(choices); setMemberCandidates(candidates); setPolicies(policyChoices); if (projectTaskResult) { setTasks(projectTaskResult.results); setTaskSummary(projectTaskResult.summary); } }
      })
      .catch(() => { if (current) setError("Project details could not be loaded. Check your access and try again."); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [projectId, canViewMembers, canUpdate, canUpdateAll, canManage, canViewTasks, hasPermission]);

  async function createTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setTaskSaving(true); setTaskError("");
    try {
      const payload: Record<string, unknown> = {
        title: String(form.get("task_title") || "").trim(),
        description: String(form.get("task_description") || "").trim(),
        assignee_membership_id: Number(form.get("task_assignee")),
        priority: String(form.get("task_priority") || "medium"),
        start_date: form.get("task_start_date") || null,
        due_date: form.get("task_due_date") || null,
      };
      if (form.get("task_policy")) payload.submission_policy_id = Number(form.get("task_policy"));
      if (form.get("task_reviewer")) payload.reviewer_membership_id = Number(form.get("task_reviewer"));
      await createProjectTask(projectId, payload);
      formElement.reset();
      const result = await getProjectTasks(projectId, { page_size: String(PAGINATION_PAGE_SIZE) });
      setTasks(result.results); setTaskSummary(result.summary);
      await refreshProgress();
      setShowTaskForm(false);
    } catch (error) { setTaskError(getApiErrorMessage(error, "Task could not be created. Check project status, assignment and permissions.")); }
    finally { setTaskSaving(false); }
  }

  async function setProjectStatus(next: "active" | "on_hold") {
    setLifecycleBusy(true);
    try { setProject(await changeProjectStatus(projectId, next)); setError(""); setTaskError(""); await refreshProgress(); }
    catch (caught) {
      const message = getApiErrorMessage(caught, "Project status could not be changed. Check permissions and current status.");
      setError(message);
      setTaskError(message);
    } finally { setLifecycleBusy(false); }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSaving(true); setError("");
    try {
      setProject(await updateProject(projectId, {
        name: String(form.get("name") || "").trim(),
        description: String(form.get("description") || "").trim(),
        client_reference: String(form.get("client_reference") || "").trim(),
        manager_membership_id: form.get("manager_membership_id") ? Number(form.get("manager_membership_id")) : null,
        start_date: form.get("start_date") || null,
        due_date: form.get("due_date") || null,
        priority: String(form.get("priority") || "medium"),
        default_submission_policy_id: form.get("default_submission_policy_id") ? Number(form.get("default_submission_policy_id")) : null,
      }));
      setShowProjectDetails(false);
    } catch { setError("Project changes could not be saved. Check your permissions and dates."); }
    finally { setSaving(false); }
  }

  async function addMember() {
    if (!memberId) return;
    try {
      await addProjectMember(projectId, Number(memberId));
      setMemberId("");
      await Promise.all([refreshMembers(), refreshCandidates()]);
    } catch { setError("The member could not be added. Confirm they are active in this company."); }
  }

  async function removeMember(id: number) {
    try { await removeProjectMember(projectId, id); await Promise.all([refreshMembers(), refreshCandidates()]); }
    catch { setError("The member could not be removed. Reassign the project manager first if needed."); }
  }

  if (loading || project?.id !== projectId) return <section className="pm-page"><p className="pm-state">Loading project…</p></section>;
  if (!project) return <section className="pm-page"><p className="pm-error" role="alert">{error || "Project not found."}</p></section>;

  return <section className="pm-page">
    <PageHeader title={project.name} breadcrumbs={[{ label: "Projects", to: "/projects/list" }]}
      description={`${project.code} · ${project.project_type === "client" ? project.client_reference : "Internal project"}`}
      actions={<button type="button" className="pm-link-button pm-details-trigger" onClick={() => { setError(""); setShowProjectDetails(true); }}>Project details</button>} />
    {!showProjectDetails && error && <p className="pm-error" role="alert">{error}</p>}
    {hasPermission("project_management.projects.change_status") && project.status === "planned" && <button className="pm-secondary" onClick={() => void setProjectStatus("active")}>Start project</button>}
    {hasPermission("project_management.projects.change_status") && project.status === "active" && <button className="pm-secondary" onClick={() => void setProjectStatus("on_hold")}>Put on hold</button>}
    {hasPermission("project_management.projects.change_status") && project.status === "on_hold" && <button className="pm-secondary" onClick={() => void setProjectStatus("active")}>Resume project</button>}
    {project.status === "completed" && <p className="pm-notice" role="status">This project is completed. Tasks and history are read-only until it is archived.</p>}
    {project.status === "archived" && <p className="pm-notice" role="status">This project is archived. Its records are kept for reference and cannot be changed.</p>}
    {(canComplete && (project.status === "active" || project.status === "on_hold")) || (canArchive && (project.status === "completed" || project.status === "cancelled")) ? <section className="pm-panel pm-lifecycle">
      <div className="pm-panel-heading"><h2>Project lifecycle</h2></div>
      {canComplete && (project.status === "active" || project.status === "on_hold") && <div className="pm-lifecycle-row">
        <p className="pm-state">Completion is refused while any task is unfinished or any submission awaits review. Cancelled tasks do not block completion.</p>
        {confirming === "complete" ? <div className="pm-confirm"><span>Complete this project? It becomes read-only for task work.</span>
          <button className="pm-primary" disabled={lifecycleBusy} onClick={() => void runLifecycle("complete")}>{lifecycleBusy ? "Completing…" : "Confirm completion"}</button>
          <button className="pm-secondary" disabled={lifecycleBusy} onClick={() => setConfirming(null)}>Cancel</button></div>
          : <button className="pm-secondary" onClick={() => setConfirming("complete")}>Complete project…</button>}
      </div>}
      {canArchive && (project.status === "completed" || project.status === "cancelled") && <div className="pm-lifecycle-row">
        <p className="pm-state">Archiving keeps every task, submission, review, comment and activity record. It only makes the project read-only.</p>
        {confirming === "archive" ? <div className="pm-confirm"><span>Archive this project? It cannot be edited afterwards.</span>
          <button className="pm-primary" disabled={lifecycleBusy} onClick={() => void runLifecycle("archive")}>{lifecycleBusy ? "Archiving…" : "Confirm archive"}</button>
          <button className="pm-secondary" disabled={lifecycleBusy} onClick={() => setConfirming(null)}>Cancel</button></div>
          : <button className="pm-secondary" onClick={() => setConfirming("archive")}>Archive project…</button>}
      </div>}
    </section> : null}
    {canViewTasks && <section className="pm-panel pm-progress-panel">
      <div className="pm-panel-heading"><h2>Progress</h2>{progress && <span className="pm-state">Today is {formatDay(progress.today)} in company time</span>}</div>
      {progressError && <p className="pm-error" role="alert">{progressError}</p>}
      {progress ? <>
        <div className="pm-progress-block">
          <div className="pm-progress-label"><span>Completion ({progress.tasks.completed} of {progress.tasks.total} eligible tasks)</span><strong>{progress.tasks.progress_percent}%</strong></div>
          <div className="pm-progress" role="progressbar" aria-label="Task completion" aria-valuenow={progress.tasks.progress_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${progress.tasks.progress_percent}%` }} /></div>
        </div>
        <div className="pm-summary pm-summary-wide">
          <article><span>Pending</span><strong>{progress.tasks.pending}</strong></article>
          <article><span>In progress</span><strong>{progress.tasks.in_progress}</strong></article>
          <article><span>Awaiting review</span><strong>{progress.tasks.awaiting_review}</strong></article>
          <article><span>Requiring changes</span><strong>{progress.tasks.requiring_changes}</strong></article>
          <article className={progress.tasks.overdue ? "pm-metric-alert" : undefined}><span>Overdue</span><strong>{progress.tasks.overdue}</strong></article>
          <article><span>Due in next 7 days</span><strong>{progress.tasks.upcoming}</strong></article>
        </div>
        <div className="pm-detail-grid pm-progress-lists">
          <div>
            <h3 className="pm-subhead">Overdue</h3>
            {progress.overdue.length ? <ul className="pm-compact-list">{progress.overdue.map((task: TaskBrief) => <li key={task.id}><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.assignee_name || "Unassigned"} · due {formatDay(task.due_date)}</small></Link></li>)}</ul> : <p className="pm-state">Nothing is overdue.</p>}
          </div>
          <div>
            <h3 className="pm-subhead">Upcoming deadlines</h3>
            {progress.upcoming.length ? <ul className="pm-compact-list">{progress.upcoming.map((task: TaskBrief) => <li key={task.id}><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.assignee_name || "Unassigned"} · due {formatDay(task.due_date)}</small></Link></li>)}</ul> : <p className="pm-state">No open tasks are due in the next seven days.</p>}
          </div>
        </div>
        {progress.member_workload_visible && progress.member_workload && <>
          <h3 className="pm-subhead">Member workload</h3>
          {progress.member_workload.length ? <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Member workload"><table className="pm-table"><thead><tr><th>Member</th><th>Active</th><th>Awaiting review</th><th>Completed</th><th>Overdue</th><th>Due in 7 days</th></tr></thead><PaginatedRows><tbody>{progress.member_workload.map((row) => <tr key={row.membership_id}><td><strong>{row.name}</strong><small>{row.email}</small></td><td>{row.active_tasks}</td><td>{row.awaiting_review}</td><td>{row.completed}</td><td className={row.overdue ? "pm-overdue" : undefined}>{row.overdue}</td><td>{row.upcoming}</td></tr>)}</tbody></PaginatedRows></table></div> : <p className="pm-state">No members on this project yet.</p>}
          <p className="pm-state pm-small">Counts are workload indicators for planning, not productivity scores.</p>
        </>}
      </> : !progressError && <p className="pm-state">Loading progress…</p>}
    </section>}
    {canViewTasks && taskSummary && <section className="pm-panel pm-task-project-panel">
      <div className="pm-panel-heading"><h2>Tasks</h2><div className="pm-task-heading-actions"><strong>{taskSummary.scope === "project" ? `Project progress ${taskSummary.progress_percent}%` : `Your progress ${taskSummary.progress_percent}%`}</strong>{canCreateTasks && <button type="button" className="pm-primary" onClick={() => { setTaskError(""); setShowTaskForm(true); }}>Create task</button>}</div></div>
      <p className="pm-state">{taskSummary.total_non_cancelled} non-cancelled tasks · {taskSummary.counts.completed} completed · {taskSummary.counts.in_progress} in progress · {taskSummary.counts.todo} to do</p>
      {!showTaskForm && taskError && <p className="pm-error" role="alert">{taskError}</p>}
      <div className="pm-toolbar"><label>Status<select value={taskStatusFilter} onChange={(event) => setTaskStatusFilter(event.target.value)}><option value="">All statuses</option>{["todo", "in_progress", "in_review", "completed", "cancelled"].map((value) => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></label><label>Priority<select value={taskPriorityFilter} onChange={(event) => setTaskPriorityFilter(event.target.value)}><option value="">All priorities</option>{["low", "medium", "high", "urgent"].map((value) => <option key={value}>{value}</option>)}</select></label></div>
      {tasks.filter((task) => (!taskStatusFilter || task.status === taskStatusFilter) && (!taskPriorityFilter || task.priority === taskPriorityFilter)).length ? <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Project tasks"><table className="pm-table"><thead><tr><th>Task</th><th>Assignee</th><th>Priority</th><th>Status</th><th>Due</th></tr></thead><PaginatedRows><tbody>{tasks.filter((task) => (!taskStatusFilter || task.status === taskStatusFilter) && (!taskPriorityFilter || task.priority === taskPriorityFilter)).map((task) => <tr key={task.id}><td><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong></Link><small>{task.code}</small></td><td>{task.assignee_name}</td><td>{task.priority}</td><td><span className={`pm-status pm-status-${task.status}`}>{task.status.replaceAll("_", " ")}</span></td><td>{task.due_date || "—"}</td></tr>)}</tbody></PaginatedRows></table></div> : <p className="pm-empty">No tasks match these filters.</p>}
      {canCreateTasks && showTaskForm && <FormDialog title="Create task" className="pm-dialog" busy={taskSaving || lifecycleBusy} onClose={() => { setShowTaskForm(false); setTaskError(""); }}>
        {taskError && <p className="pm-error" role="alert">{taskError}</p>}
        <form onSubmit={(event) => void createTask(event)}>
          {project.status !== "active" && <p className="pm-state" role="status">
            {project.status === "planned" ? "Start this project before creating tasks." : project.status === "on_hold" ? "Resume this project before creating tasks." : "Tasks can only be created in active projects."}
          </p>}
          {(project.status === "planned" || project.status === "on_hold") && hasPermission("project_management.projects.change_status") &&
            <button type="button" className="pm-secondary" disabled={lifecycleBusy} onClick={() => void setProjectStatus("active")}>
              {lifecycleBusy ? "Updating…" : project.status === "planned" ? "Start project" : "Resume project"}
            </button>}
          <label>Task title<input name="task_title" required maxLength={200} /></label>
          <label>Assignee<select name="task_assignee" required defaultValue=""><option value="" disabled>Select a project member</option>{members.map((person) => <option key={person.membership_id} value={person.membership_id}>{person.name}</option>)}</select></label>
          <div className="pm-form-row"><label>Priority<select name="task_priority" defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></label><label>Due date<input name="task_due_date" type="date" /></label></div>
          {hasPermission("project_management.policies.assign") && <><label>Task submission policy<select name="task_policy" defaultValue=""><option value="">Use project/company/system default</option>{policies.map((policy) => <option key={policy.id} value={policy.id}>{policy.name}{policy.is_company_default ? " · Company default" : ""}</option>)}</select><small>Effective now: {project.default_submission_policy_name || policies.find((policy) => policy.is_company_default)?.name || "System default (description + review)"}</small></label><label>Reviewer (optional override)<select name="task_reviewer" defaultValue=""><option value="">Use policy reviewer rule</option>{members.map((person) => <option key={person.membership_id} value={person.membership_id}>{person.name}</option>)}</select></label></>}
          <label>Description<textarea name="task_description" rows={3} /></label>
          <div className="pm-dialog-actions"><button type="button" className="pm-secondary" disabled={taskSaving || lifecycleBusy} onClick={() => { setShowTaskForm(false); setTaskError(""); }}>Cancel</button><button className="pm-primary" disabled={taskSaving || project.status !== "active"}>{taskSaving ? "Creating…" : "Create task"}</button></div>
        </form>
      </FormDialog>}
    </section>}
    {showProjectDetails && <FormDialog title="Project details" className="pm-dialog pm-details-dialog" busy={saving} onClose={() => setShowProjectDetails(false)}>
      {error && <p className="pm-error" role="alert">{error}</p>}
      <div className="pm-detail-grid">
      <section className="pm-panel">
        {canUpdate ? <form className="pm-form" onSubmit={(event) => void save(event)}>
          <label>Project name<input name="name" defaultValue={project.name} required maxLength={200} /></label>
          <label>Project manager<select name="manager_membership_id" defaultValue={project.manager_membership_id?.toString() || ""}>
            <option value="">Unassigned</option>
            {project.manager_membership_id && !eligible.some((person) => person.id === project.manager_membership_id) && <option value={project.manager_membership_id}>{project.manager_name || "Current manager"} (current)</option>}
            {eligible.map((person) => <option value={person.id} key={person.id}>{person.name} · {person.email}</option>)}
          </select></label>
          {hasPermission("project_management.policies.assign") && <label>Project default submission policy<select name="default_submission_policy_id" defaultValue={project.default_submission_policy_id?.toString() || ""}><option value="">Use company or system default</option>{policies.map((policy) => <option key={policy.id} value={policy.id}>{policy.name}</option>)}</select></label>}
          {project.project_type === "client" && <label>Client name or reference<input name="client_reference" defaultValue={project.client_reference} required maxLength={200} /></label>}
          <div className="pm-form-row"><label>Start date<input name="start_date" type="date" defaultValue={project.start_date || ""} /></label><label>Due date<input name="due_date" type="date" defaultValue={project.due_date || ""} /></label></div>
          <label>Priority<select name="priority" defaultValue={project.priority}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
          <label>Description<textarea name="description" rows={5} defaultValue={project.description} /></label>
          <div className="pm-dialog-actions"><button type="button" className="pm-secondary" disabled={saving} onClick={() => setShowProjectDetails(false)}>Cancel</button><button className="pm-primary" disabled={saving}>{saving ? "Saving…" : "Save changes"}</button></div>
        </form> : <dl className="pm-facts"><dt>Status</dt><dd>{project.status.replaceAll("_", " ")}</dd><dt>Priority</dt><dd>{project.priority}</dd><dt>Manager</dt><dd>{project.manager_name || "Unassigned"}</dd><dt>Dates</dt><dd>{project.start_date || "—"} to {project.due_date || "—"}</dd><dt>Description</dt><dd>{project.description || "No description"}</dd></dl>}
      </section>
      <section className="pm-panel"><h2>Project members</h2>
        {canManage && <div className="pm-add-member"><select aria-label="Choose active company member" value={memberId} onFocus={() => void refreshCandidates()} onChange={(event) => setMemberId(event.target.value)}><option value="">Add an active company member…</option>{memberCandidates.map((person) => <option value={person.id} key={person.id}>{person.name} · {person.email}</option>)}</select><button className="pm-secondary" disabled={!memberId} onClick={() => void addMember()}>Add</button></div>}
        {canViewMembers ? <ul className="pm-member-list">{members.map((member) => <li key={`${member.membership_id}-${member.joined_at}`}><span><strong>{member.name}</strong><small>{member.email || "Former member"}</small></span>{canManage && member.membership_id !== project.manager_membership_id && <button className="pm-link-button" onClick={() => void removeMember(member.membership_id)}>Remove</button>}</li>)}</ul> : <p className="pm-state">You do not have permission to view project membership details.</p>}
      </section>
      </div>
      {!canUpdate && <div className="pm-dialog-actions"><button type="button" className="pm-secondary" onClick={() => setShowProjectDetails(false)}>Close</button></div>}
    </FormDialog>}
  </section>;
}
