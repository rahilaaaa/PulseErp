import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import { getProjectOverview } from "../api";
import { formatDay, label } from "../format";
import type { ProjectOverview } from "../types";
import "../project-management.css";

const projectStatuses = [
  ["planned", "Planned"], ["active", "Active"], ["on_hold", "On hold"],
  ["completed", "Completed"], ["cancelled", "Cancelled"], ["archived", "Archived"],
] as const;

export default function ProjectOverviewPage() {
  const [data, setData] = useState<ProjectOverview>();
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    getProjectOverview()
      .then((result) => { if (current) { setData(result); setError(""); } })
      .catch(() => { if (current) setError("Project summary could not be loaded. Check your connection and try again."); });
    return () => { current = false; };
  }, []);

  if (error) return <section className="pm-page"><PageHeader title="Project Overview" description="Projects and task progress in your visible scope." /><p className="pm-error" role="alert">{error}</p></section>;
  if (!data) return <section className="pm-page"><PageHeader title="Project Overview" description="Projects and task progress in your visible scope." /><p className="pm-state">Loading overview…</p></section>;

  const tasks = data.tasks;
  return <section className="pm-page">
    <PageHeader
      title="Project Overview"
      description={data.today ? `Figures use company time. Today is ${formatDay(data.today)}.` : "Projects and task progress in your visible scope."}
    />

    <h2 className="pm-section-title">Projects</h2>
    <div className="pm-summary">
      <article><span>Projects in scope</span><strong>{data.total}</strong></article>
      {projectStatuses.map(([key, text]) => <article key={key}><span>{text}</span><strong>{data.by_status[key] ?? 0}</strong></article>)}
    </div>

    {tasks ? <>
      <h2 className="pm-section-title">Tasks</h2>
      <div className="pm-summary pm-summary-wide">
        <article><span>Total tasks</span><strong>{tasks.total}</strong></article>
        <article title="To Do"><span>Pending</span><strong>{tasks.pending}</strong></article>
        <article><span>In progress</span><strong>{tasks.in_progress}</strong></article>
        <article><span>Awaiting review</span><strong>{tasks.awaiting_review}</strong></article>
        <article><span>Requiring changes</span><strong>{tasks.requiring_changes}</strong></article>
        <article><span>Completed</span><strong>{tasks.completed}</strong></article>
        <article className={tasks.overdue ? "pm-metric-alert" : undefined}><span>Overdue</span><strong>{tasks.overdue}</strong></article>
        <article><span>Due in next 7 days</span><strong>{tasks.upcoming}</strong></article>
      </div>
      <div className="pm-progress-block">
        <div className="pm-progress-label"><span>Completion across eligible tasks</span><strong>{tasks.progress_percent}%</strong></div>
        <div className="pm-progress" role="progressbar" aria-label="Task completion" aria-valuenow={tasks.progress_percent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${tasks.progress_percent}%` }} /></div>
        <p className="pm-state pm-small">Cancelled tasks are excluded. Tasks awaiting review are not counted as completed. “In progress” excludes tasks sent back for changes, which are counted separately.</p>
      </div>

      <section className="pm-panel pm-upcoming-panel">
        <div className="pm-panel-heading"><h2>Upcoming deadlines</h2><span className="pm-state">{data.upcoming_until ? `Until ${formatDay(data.upcoming_until)}` : ""}</span></div>
        {data.upcoming && data.upcoming.length > 0 ? <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Upcoming deadlines"><table className="pm-table">
          <thead><tr><th>Task</th><th>Project</th><th>Assignee</th><th>Status</th><th>Due</th></tr></thead>
          <tbody>{data.upcoming.map((task) => <tr key={task.id}>
            <td><Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.code}</small></Link></td>
            <td>{task.project_name}</td>
            <td>{task.assignee_name || "—"}</td>
            <td><span className={`pm-status pm-status-${task.status}`}>{label(task.status)}</span></td>
            <td>{formatDay(task.due_date)}</td>
          </tr>)}</tbody>
        </table></div> : <p className="pm-empty">No open tasks are due in the next seven days.</p>}
      </section>
    </> : <p className="pm-state">Task figures are not included for your role.</p>}

    {data.total === 0 && <div className="pm-empty"><h2>No projects to show</h2><p>Create a project or ask to be added to one.</p></div>}
  </section>;
}
