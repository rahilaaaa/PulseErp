import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getTasks } from "../../project-management/api";
import type { TaskPage } from "../../project-management/types";

export default function AssignedTasksWidget() {
  const [data, setData] = useState<TaskPage | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let current = true;
    void getTasks({ mine: "true", bucket: "all", page_size: "5", ordering: "due_date" })
      .then((result) => { if (current) { setData(result); setError(false); } })
      .catch(() => { if (current) setError(true); });
    return () => { current = false; };
  }, []);

  const summary = data?.summary;
  return <section className="dashboard-section dashboard-tasks" aria-labelledby="dashboard-tasks-title">
    <div className="dashboard-section-heading">
      <div>
        <h2 id="dashboard-tasks-title">My assigned tasks</h2>
        <p>Your work in Project Management.</p>
      </div>
      <Link to="/projects/my-tasks">View all tasks</Link>
    </div>
    {error && <div className="dashboard-card dashboard-state" role="alert">Assigned tasks could not be loaded. Open My Tasks to try again.</div>}
    {!error && !data && <div className="dashboard-card dashboard-state">Loading assigned tasks...</div>}
    {!error && data && <>
      {summary && <div className="dashboard-task-summary" aria-label="Assigned task summary">
        <span><strong>{summary.pending ?? 0}</strong> To do</span>
        <span><strong>{summary.in_progress ?? 0}</strong> In progress</span>
        <span><strong>{summary.awaiting_review ?? 0}</strong> Awaiting review</span>
        <span><strong>{summary.overdue ?? 0}</strong> Overdue</span>
      </div>}
      {data.results.length === 0 ? <div className="dashboard-card dashboard-empty"><p>No tasks are assigned to you.</p></div> :
        <ul className="dashboard-task-list">{data.results.map((task) => <li key={task.id}>
          <Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.project_name} · {task.status.replaceAll("_", " ")}{task.due_date ? ` · Due ${task.due_date}` : ""}</small></Link>
        </li>)}</ul>}
    </>}
  </section>;
}
