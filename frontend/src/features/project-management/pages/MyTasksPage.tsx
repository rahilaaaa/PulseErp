import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import { getApiErrorMessage, getTasks, startTask } from "../api";
import { formatDay, label } from "../format";
import type { Task, TaskBucket, TaskPage, TaskPageSummary } from "../types";
import "../project-management.css";

import { PAGINATION_PAGE_SIZE as PAGE_SIZE } from "../../../shared/config/pagination";

const buckets: { key: TaskBucket; text: string; count: (summary?: TaskPageSummary) => number | undefined }[] = [
  { key: "all", text: "Assigned", count: (s) => s?.total },
  { key: "todo", text: "To do", count: (s) => s?.pending },
  { key: "in_progress", text: "In progress", count: (s) => s?.in_progress },
  { key: "in_review", text: "Awaiting review", count: (s) => s?.awaiting_review },
  { key: "changes_requested", text: "Changes requested", count: (s) => s?.requiring_changes },
  { key: "completed", text: "Completed", count: (s) => s?.completed },
  { key: "overdue", text: "Overdue", count: (s) => s?.overdue },
  { key: "upcoming", text: "Upcoming", count: (s) => s?.upcoming },
];

const sorts = [
  ["-created_at", "Newest first"],
  ["due_date", "Due date, earliest first"],
  ["-due_date", "Due date, latest first"],
  ["-priority", "Priority, most urgent first"],
  ["title", "Title, A to Z"],
  ["status", "Status"],
] as const;

type Filters = { bucket: TaskBucket; search: string; priority: string; project_id: string; due_after: string; due_before: string; ordering: string };

const initialFilters: Filters = { bucket: "all", search: "", priority: "", project_id: "", due_after: "", due_before: "", ordering: "-created_at" };

function queryFor(filters: Filters, page: number): Record<string, string> {
  const params: Record<string, string> = { mine: "true", page_size: String(PAGE_SIZE), page: String(page) };
  Object.entries(filters).forEach(([key, value]) => { if (value) params[key] = value; });
  return params;
}

export default function MyTasksPage() {
  const [filters, setFilters] = useState<Filters>(initialFilters);
  const [page, setPage] = useState(1);
  const [loadedData, setResult] = useState<TaskPage>();
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [loadError, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  const requestKey = useMemo(() => ({ filters, page, reloadKey }), [filters, page, reloadKey]);
  const [completedRequest, setCompletedRequest] = useState<object | null>(null);
  const loading = completedRequest !== requestKey;
  const result = loading || loadError ? undefined : loadedData;
  const error = loading ? "" : loadError;

  useEffect(() => {
    const { filters, page } = requestKey;
    let current = true;
    getTasks(queryFor(filters, page))
      .then((data) => {
        if (!current) return;
        setResult(data);
        setError("");
        setProjects((existing) => ({ ...existing, ...Object.fromEntries(data.results.map((task) => [task.project_id, task.project_name])) }));
      })
      .catch(() => { if (current) setError("Your tasks could not be loaded. Check your connection and try again."); })
      .finally(() => { if (current) setCompletedRequest(requestKey); });
    return () => { current = false; };
  }, [requestKey]);

  function update(next: Partial<Filters>) {
    setFilters((existing) => ({ ...existing, ...next }));
    setPage(1);
  }

  async function begin(task: Task) {
    setBusy(task.id);
    setActionError("");
    try {
      await startTask(task.id);
      setReloadKey((value) => value + 1);
    } catch (caught) {
      setActionError(getApiErrorMessage(caught, "This task could not be started. Check its status and whether its project is active."));
    } finally {
      setBusy("");
    }
  }

  const summary = result?.summary;
  const pageCount = Math.max(1, Math.ceil((result?.count ?? 0) / PAGE_SIZE));
  const hasFilters = Boolean(filters.search || filters.priority || filters.project_id || filters.due_after || filters.due_before || filters.bucket !== "all");

  return <section className="pm-page">
    <PageHeader title="My Tasks" description={summary?.today ? `Work assigned to you. Overdue and upcoming use company time (today is ${formatDay(summary.today)}).` : "Work assigned to you across your projects."} />

    <div className="pm-tabs" role="group" aria-label="Task groups">
      {buckets.map((tab) => {
        const count = tab.count(summary);
        return <button key={tab.key} type="button" aria-pressed={filters.bucket === tab.key}
          className={`pm-tab${filters.bucket === tab.key ? " pm-tab-active" : ""}`} onClick={() => update({ bucket: tab.key })}>
          {tab.text}{count !== undefined && <span className="pm-tab-count">{count}</span>}
        </button>;
      })}
    </div>

    <div className="pm-toolbar pm-task-filters">
      <label>Search<input value={filters.search} onChange={(event) => update({ search: event.target.value })} placeholder="Task, code or project" /></label>
      <label>Project<select value={filters.project_id} onChange={(event) => update({ project_id: event.target.value })}><option value="">All projects</option>{Object.entries(projects).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Priority<select value={filters.priority} onChange={(event) => update({ priority: event.target.value })}><option value="">All priorities</option>{["low", "medium", "high", "urgent"].map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
      <label>Due after<input type="date" value={filters.due_after} onChange={(event) => update({ due_after: event.target.value })} /></label>
      <label>Due before<input type="date" value={filters.due_before} onChange={(event) => update({ due_before: event.target.value })} /></label>
      <label>Sort by<select value={filters.ordering} onChange={(event) => update({ ordering: event.target.value })}>{sorts.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></label>
    </div>

    {hasFilters && <button type="button" className="pm-link-button pm-clear" onClick={() => { setFilters(initialFilters); setPage(1); }}>Clear filters</button>}
    {error && <p className="pm-error" role="alert">{error}</p>}
    {actionError && <p className="pm-error" role="alert">{actionError}</p>}

    {loading && !result ? <p className="pm-state">Loading tasks…</p> : result && result.results.length > 0 ? <>
      <div className="pm-table-wrap" role="region" aria-label="My tasks" tabIndex={0} aria-busy={loading}><table className="pm-table">
        <thead><tr><th>Task</th><th>Priority</th><th>Status</th><th>Start</th><th>Due</th><th>Assigned by</th><th>Action</th></tr></thead>
        <tbody>{result.results.map((task) => <tr key={task.id}>
          <td><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.project_name} · {task.code}</small></Link></td>
          <td>{task.priority}</td>
          <td><span className={`pm-status pm-status-${task.status}`}>{label(task.status)}</span></td>
          <td>{formatDay(task.start_date)}</td>
          <td className={task.due_date && summary?.today && task.due_date < summary.today && !["completed", "cancelled"].includes(task.status) ? "pm-overdue" : undefined}>{formatDay(task.due_date)}</td>
          <td>{task.assigned_by_name || "—"}</td>
          <td>{task.status === "todo" && <button className="pm-secondary" disabled={busy === task.id} onClick={() => void begin(task)}>{busy === task.id ? "Starting…" : "Start"}</button>}</td>
        </tr>)}</tbody>
      </table></div>
      <div className="pm-pagination">
        <button className="pm-secondary" disabled={page <= 1 || loading} onClick={() => setPage((value) => value - 1)}>Previous</button>
        <span>Page {page} of {pageCount} · {result.count} tasks</span>
        <button className="pm-secondary" disabled={page >= pageCount || loading} onClick={() => setPage((value) => value + 1)}>Next</button>
      </div>
    </> : !loading && !error && <div className="pm-empty"><h2>{hasFilters ? "No tasks match these filters" : "No tasks assigned to you"}</h2><p>{hasFilters ? "Try another group or clear the filters." : "Work assigned to you will appear here."}</p></div>}
  </section>;
}
