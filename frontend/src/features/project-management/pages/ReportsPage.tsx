import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import { usePermissions } from "../../authorization/usePermissions";
import {
  getApiErrorMessage, getProjects, getReportEmployeeWorkload, getReportOverdueTasks,
  getReportProjectProgress, getReportSubmissions, getReportTaskStatus,
} from "../api";
import { formatDay, label } from "../format";
import type { Paginated, Project, ProjectProgressRow, SubmissionReportRow, TaskBrief, WorkloadRow } from "../types";
import "../project-management.css";

import { PAGINATION_PAGE_SIZE as PAGE_SIZE } from "../../../shared/config/pagination";

type ReportKey = "projects" | "tasks" | "overdue" | "submissions" | "workload";

const reports: { key: ReportKey; text: string; permission?: string; dateField: string }[] = [
  { key: "projects", text: "Project progress", dateField: "Date field: project due date." },
  { key: "tasks", text: "Task status", dateField: "Date field: task due date. Undated tasks appear only when no date range is set." },
  { key: "overdue", text: "Overdue tasks", dateField: "Date field: task due date. Overdue means due before today in company time." },
  { key: "submissions", text: "Submissions and reviews", dateField: "Date field: submission date. Drafts have no submission date and appear only without a range." },
  { key: "workload", text: "Employee workload", permission: "project_management.workload.view", dateField: "Date field: task due date. Without a range, all open and completed work is counted." },
];

type Filters = { project_id: string; status: string; state: string; due_after: string; due_before: string; submitted_after: string; submitted_before: string };
const emptyFilters: Filters = { project_id: "", status: "", state: "", due_after: "", due_before: "", submitted_after: "", submitted_before: "" };

const statusOptions: Record<ReportKey, { value: string; text: string }[]> = {
  projects: [["planned", "Planned"], ["active", "Active"], ["on_hold", "On hold"], ["completed", "Completed"], ["cancelled", "Cancelled"], ["archived", "Archived"]].map(([value, text]) => ({ value, text })),
  tasks: [["todo", "To do"], ["in_progress", "In progress"], ["in_review", "In review"], ["completed", "Completed"], ["cancelled", "Cancelled"]].map(([value, text]) => ({ value, text })),
  overdue: [],
  submissions: [["draft", "Draft"], ["awaiting_review", "Awaiting review"], ["approved", "Approved"], ["changes_requested", "Changes requested"]].map(([value, text]) => ({ value, text })),
  workload: [],
};

function paramsFor(report: ReportKey, filters: Filters, page: number): Record<string, string> {
  const pick = (keys: (keyof Filters)[]) => Object.fromEntries(keys.map((key) => [key, filters[key]]).filter(([, value]) => value)) as Record<string, string>;
  const common = { page: String(page), page_size: String(PAGE_SIZE) };
  switch (report) {
    case "projects": return { ...common, ...pick(["project_id", "status", "due_after", "due_before"]) };
    case "tasks": return { ...common, ...pick(["project_id", "status", "due_after", "due_before"]) };
    case "overdue": return { ...common, ...pick(["project_id", "due_after", "due_before"]) };
    case "submissions": return { ...common, ...pick(["project_id", "state", "submitted_after", "submitted_before"]) };
    case "workload": return { ...common, ...pick(["project_id", "due_after", "due_before"]) };
  }
}

function Metric({ label: text, value, alert }: { label: string; value: ReactNode; alert?: boolean }) {
  return <article className={alert ? "pm-metric-alert" : undefined}><span>{text}</span><strong>{value}</strong></article>;
}

function Table({ headers, children }: { headers: string[]; children: ReactNode }) {
  return <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Report results"><table className="pm-table"><thead><tr>{headers.map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}

export default function ReportsPage() {
  const { hasPermission } = usePermissions();
  const available = reports.filter((report) => !report.permission || hasPermission(report.permission));
  const [report, setReport] = useState<ReportKey>("projects");
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [page, setPage] = useState(1);
  const [loadedData, setData] = useState<Paginated<unknown> & { summary?: Record<string, unknown> }>();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loadError, setError] = useState("");

  useEffect(() => {
    let current = true;
    getProjects({ page_size: String(PAGE_SIZE) })
      .then((result) => { if (current) setProjects(result.results); })
      .catch(() => { if (current) setProjects([]); });
    return () => { current = false; };
  }, []);

  const activeReport = available.find((item) => item.key === report) ?? available[0];
  const activeKey = activeReport?.key ?? "projects";

  const [completedRequest, setCompletedRequest] = useState<{ activeKey: ReportKey; filters: Filters; page: number }>();
  const loading = completedRequest?.activeKey !== activeKey ||
    completedRequest.filters !== filters || completedRequest.page !== page;
  const data = loading || loadError ? undefined : loadedData;
  const error = loading ? "" : loadError;

  useEffect(() => {
    let current = true;
    const params = paramsFor(activeKey, filters, page);
    const request = (() => {
      switch (activeKey) {
        case "projects": return getReportProjectProgress(params);
        case "tasks": return getReportTaskStatus(params);
        case "overdue": return getReportOverdueTasks(params);
        case "submissions": return getReportSubmissions(params);
        case "workload": return getReportEmployeeWorkload(params);
      }
    })();
    request
      .then((result) => { if (current) { setData(result as Paginated<unknown> & { summary?: Record<string, unknown> }); setError(""); } })
      .catch((caught) => { if (current) setError(getApiErrorMessage(caught, "This report could not be loaded. Check your access and the filters.")); })
      .finally(() => { if (current) setCompletedRequest({ activeKey, filters, page }); });
    return () => { current = false; };
  }, [activeKey, filters, page]);

  function switchReport(next: ReportKey) {
    setReport(next);
    setFilters(emptyFilters);
    setPage(1);
    setData(undefined);
  }

  function update(next: Partial<Filters>) {
    setFilters((existing) => ({ ...existing, ...next }));
    setPage(1);
  }

  const pageCount = Math.max(1, Math.ceil((data?.count ?? 0) / PAGE_SIZE));
  const summary = data?.summary as Record<string, number | string> | undefined;
  const dateRangeError = (filters.due_after && filters.due_before && filters.due_before < filters.due_after) || (filters.submitted_after && filters.submitted_before && filters.submitted_before < filters.submitted_after);

  return <section className="pm-page">
    <PageHeader title="Reports" description="Read-only reports for the projects, tasks and people you can see." />

    <div className="pm-tabs" role="group" aria-label="Reports">
      {available.map((item) => <button key={item.key} type="button" aria-pressed={activeKey === item.key}
        className={`pm-tab${activeKey === item.key ? " pm-tab-active" : ""}`} onClick={() => switchReport(item.key)}>{item.text}</button>)}
    </div>
    {activeReport && <p className="pm-state pm-small">{activeReport.dateField}</p>}

    <div className="pm-toolbar pm-task-filters">
      <label>Project<select value={filters.project_id} onChange={(event) => update({ project_id: event.target.value })}><option value="">All projects</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
      {statusOptions[activeKey].length > 0 && activeKey !== "submissions" && <label>{activeKey === "projects" ? "Project status" : "Task status"}<select value={filters.status} onChange={(event) => update({ status: event.target.value })}><option value="">All</option>{statusOptions[activeKey].map((option) => <option key={option.value} value={option.value}>{option.text}</option>)}</select></label>}
      {activeKey === "submissions" && <label>Review state<select value={filters.state} onChange={(event) => update({ state: event.target.value })}><option value="">All states</option>{statusOptions.submissions.map((option) => <option key={option.value} value={option.value}>{option.text}</option>)}</select></label>}
      {activeKey === "submissions" ? <>
        <label>Submitted from<input type="date" value={filters.submitted_after} onChange={(event) => update({ submitted_after: event.target.value })} /></label>
        <label>Submitted to<input type="date" value={filters.submitted_before} onChange={(event) => update({ submitted_before: event.target.value })} /></label>
      </> : <>
        <label>Due from<input type="date" value={filters.due_after} onChange={(event) => update({ due_after: event.target.value })} /></label>
        <label>Due to<input type="date" value={filters.due_before} onChange={(event) => update({ due_before: event.target.value })} /></label>
      </>}
    </div>
    {dateRangeError && <p className="pm-error" role="alert">The end date cannot be earlier than the start date.</p>}
    {error && <p className="pm-error" role="alert">{error}</p>}

    {summary && <div className="pm-summary pm-summary-wide">
      {activeKey === "tasks" && <>
        <Metric label="Total tasks" value={summary.total as number} />
        <Metric label="Completed" value={summary.completed as number} />
        <Metric label="Awaiting review" value={summary.awaiting_review as number} />
        <Metric label="Requiring changes" value={summary.requiring_changes as number} />
        <Metric label="Overdue" value={summary.overdue as number} alert={Number(summary.overdue) > 0} />
      </>}
      {activeKey === "overdue" && <Metric label="Overdue tasks" value={summary.count as number} alert={Number(summary.count) > 0} />}
      {activeKey === "submissions" && <>
        <Metric label="Drafts" value={summary.draft as number} />
        <Metric label="Awaiting review" value={summary.awaiting_review as number} />
        <Metric label="Approved" value={summary.approved as number} />
        <Metric label="Changes requested" value={summary.changes_requested as number} />
      </>}
    </div>}

    {loading && !data ? <p className="pm-state">Loading report…</p> : data && data.results.length > 0 ? <>
      {activeKey === "projects" && <Table headers={["Project", "Status", "Due", "Tasks", "Completed", "Progress", "Overdue", "Awaiting review"]}>
        {(data.results as ProjectProgressRow[]).map((row) => <tr key={row.project_id}>
          <td><Link to={`/projects/list/${row.project_id}`}><strong>{row.name}</strong><small>{row.code}</small></Link></td>
          <td><span className={`pm-status pm-status-${row.status}`}>{label(row.status)}</span></td>
          <td>{formatDay(row.due_date)}</td><td>{row.total_tasks}</td><td>{row.completed_tasks}</td>
          <td><div className="pm-progress pm-progress-inline" role="progressbar" aria-label="Task completion" aria-valuenow={row.progress_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${row.progress_percent}%` }} /></div>{row.progress_percent}%</td>
          <td>{row.overdue}</td><td>{row.awaiting_review}</td>
        </tr>)}
      </Table>}
      {(activeKey === "tasks" || activeKey === "overdue") && <Table headers={["Task", "Project", "Assignee", "Status", "Priority", "Due"]}>
        {(data.results as TaskBrief[]).map((task) => <tr key={task.id}>
          <td><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.code}</small></Link></td>
          <td>{task.project_name}</td><td>{task.assignee_name || "—"}</td>
          <td><span className={`pm-status pm-status-${task.status}`}>{label(task.status)}</span></td>
          <td>{task.priority}</td>
          <td className={activeKey === "overdue" ? "pm-overdue" : undefined}>{formatDay(task.due_date)}</td>
        </tr>)}
      </Table>}
      {activeKey === "submissions" && <Table headers={["Task", "Project", "Submitted by", "Version", "Review", "Submitted", "Decided"]}>
        {(data.results as SubmissionReportRow[]).map((row) => <tr key={row.id}>
          <td><Link to={`/projects/tasks/${row.task_id}`}><strong>{row.task_title}</strong><small>{row.task_code}</small></Link></td>
          <td>{row.project_name}</td><td>{row.subject_name || "—"}</td><td>{row.version}</td>
          <td>{row.review_decision ? label(row.review_decision) : row.status === "draft" ? "Draft" : "Awaiting review"}</td>
          <td>{formatDay(row.submitted_at?.slice(0, 10))}</td><td>{formatDay(row.decided_at?.slice(0, 10))}</td>
        </tr>)}
      </Table>}
      {activeKey === "workload" && <Table headers={["Employee", "Projects", "Active", "Awaiting review", "Requiring changes", "Completed", "Overdue", "Due in 7 days"]}>
        {(data.results as WorkloadRow[]).map((row) => <tr key={row.membership_id}>
          <td><strong>{row.name}</strong><small>{row.email}</small></td>
          <td>{row.assigned_projects}</td><td>{row.active_tasks}</td><td>{row.awaiting_review}</td><td>{row.requiring_changes}</td>
          <td>{row.completed}</td><td className={row.overdue ? "pm-overdue" : undefined}>{row.overdue}</td><td>{row.upcoming}</td>
        </tr>)}
      </Table>}
      <div className="pm-pagination">
        <button className="pm-secondary" disabled={page <= 1 || loading} onClick={() => setPage((value) => value - 1)}>Previous</button>
        <span>Page {page} of {pageCount} · {data.count} rows</span>
        <button className="pm-secondary" disabled={page >= pageCount || loading} onClick={() => setPage((value) => value + 1)}>Next</button>
      </div>
    </> : !loading && !error && data && <div className="pm-empty"><h2>No rows for these filters</h2><p>Change the project or date range to see results.</p></div>}
    {activeKey === "workload" && <p className="pm-state pm-small">Counts are workload indicators for planning. They are not productivity scores or hours.</p>}
  </section>;
}
