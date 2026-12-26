import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PageHeader from "../../../shared/components/PageHeader";
import { usePermissions } from "../../authorization/usePermissions";
import { PAGINATION_PAGE_SIZE } from "../../../shared/config/pagination";
import { getTasks, startTask } from "../api";
import type { Task, TaskPage, TaskStatus } from "../types";
import "../project-management.css";

const columns: { key: TaskStatus; title: string }[] = [
  { key: "todo", title: "To Do" }, { key: "in_progress", title: "In Progress" },
  { key: "in_review", title: "In Review" }, { key: "completed", title: "Completed" },
];

export default function TaskBoardPage() {
  const [page, setPage] = useState<TaskPage>();
  const [search, setSearch] = useState("");
  const [priority, setPriority] = useState("");
  const [projectId, setProjectId] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [projectChoices, setProjectChoices] = useState<{ id: string; name: string }[]>([]);
  const [assigneeChoices, setAssigneeChoices] = useState<{ id: string; name: string }[]>([]);
  const { hasPermission } = usePermissions();
  const canFilterAssignees = hasPermission("project_management.tasks.view_project") || hasPermission("project_management.tasks.view_all");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  async function refresh() {
    const result = await getTasks({ search, priority, page_size: String(PAGINATION_PAGE_SIZE), ...(projectId ? { project_id: projectId } : {}), ...(assigneeId && canFilterAssignees ? { assignee_membership_id: assigneeId } : {}) });
    setPage(result);
    setProjectChoices((existing) => [...new Map([...existing, ...result.results.map((task) => ({ id: task.project_id, name: task.project_name }))].map((row) => [row.id, row])).values()]);
    setAssigneeChoices((existing) => [...new Map([...existing, ...result.results.map((task) => ({ id: String(task.assignee_membership_id), name: task.assignee_name }))].map((row) => [row.id, row])).values()]);
  }
  useEffect(() => {
    let current = true;
    getTasks({ search, priority, page_size: String(PAGINATION_PAGE_SIZE), ...(projectId ? { project_id: projectId } : {}), ...(assigneeId && canFilterAssignees ? { assignee_membership_id: assigneeId } : {}) })
      .then((result) => { if (current) { setPage(result); setProjectChoices((existing) => [...new Map([...existing, ...result.results.map((task) => ({ id: task.project_id, name: task.project_name }))].map((row) => [row.id, row])).values()]); setAssigneeChoices((existing) => [...new Map([...existing, ...result.results.map((task) => ({ id: String(task.assignee_membership_id), name: task.assignee_name }))].map((row) => [row.id, row])).values()]); setError(""); } })
      .catch(() => { if (current) setError("The task board could not be loaded for your current permissions."); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [search, priority, projectId, assigneeId, canFilterAssignees]);

  async function begin(task: Task) {
    setBusy(task.id); setError("");
    try { await startTask(task.id); await refresh(); setError(""); }
    catch { setError("The task could not be started. Refresh the board and check task access."); }
    finally { setBusy(""); }
  }

  async function goToPage(url: string | null) {
    if (!url) return;
    try {
      const pageNumber = new URL(url, window.location.origin).searchParams.get("page") || "1";
      setPage(await getTasks({ search, priority, page_size: String(PAGINATION_PAGE_SIZE), page: pageNumber, ...(projectId ? { project_id: projectId } : {}), ...(assigneeId && canFilterAssignees ? { assignee_membership_id: assigneeId } : {}) }));
    } catch { setError("The next board page could not be loaded."); }
  }

  return <section className="pm-page">
    <PageHeader title="Task Board" description="Tasks visible to your permissions. Use the Start action to move an assigned task into work." />
    <div className="pm-toolbar"><label>Search<input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Task or project" /></label><label>Priority<select value={priority} onChange={(e) => setPriority(e.target.value)}><option value="">All priorities</option>{["low", "medium", "high", "urgent"].map((p) => <option key={p}>{p}</option>)}</select></label>
      <label>Project<select value={projectId} onChange={(e) => setProjectId(e.target.value)}><option value="">All projects</option>{projectChoices.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
      {canFilterAssignees && <label>Assignee<select value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)}><option value="">All assignees</option>{assigneeChoices.map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}</select></label>}
    </div>
    {error && <p role="alert" className="pm-error">{error}</p>}
    {loading ? <p className="pm-state">Loading board…</p> : <div className="pm-board">
      {columns.map((column) => <section className="pm-board-column" key={column.key} aria-label={`${column.title} tasks`}>
        <h2>{column.title}<span>{page?.results.filter((task) => task.status === column.key).length ?? 0}</span></h2>
        {(page?.results.filter((task) => task.status === column.key) || []).map((task) => <article className="pm-task-card" key={task.id}>
          <Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong></Link>
          <small>{task.project_name}</small>
          <div className="pm-task-card-meta"><span>{task.assignee_name}</span><span>{task.priority}</span></div>
          <div className="pm-task-card-meta"><span>{task.due_date ? `Due ${task.due_date}` : "No due date"}</span>{task.due_date && task.due_date < new Date().toISOString().slice(0, 10) && !["completed", "cancelled"].includes(task.status) && <span className="pm-overdue">Overdue</span>}</div>
          {column.key === "todo" && <button className="pm-secondary" disabled={busy === task.id} onClick={() => void begin(task)}>{busy === task.id ? "Starting…" : "Start task"}</button>}
        </article>)}
        {page?.results.every((task) => task.status !== column.key) && <p className="pm-state">No tasks</p>}
      </section>)}
    </div>}
    {page && (page.next || page.previous) && <div className="pm-pagination"><button className="pm-secondary" disabled={!page.previous} onClick={() => void goToPage(page.previous)}>Previous</button><span>{page.count} tasks</span><button className="pm-secondary" disabled={!page.next} onClick={() => void goToPage(page.next)}>Next</button></div>}
    <p className="pm-state">In Review and Completed are read-only columns in Phase 2. Task completion requires a future submission and review workflow.</p>
  </section>;
}
