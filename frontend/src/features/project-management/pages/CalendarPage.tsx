import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import { getApiErrorMessage, getCalendar } from "../api";
import { addDays, formatDay, label, parseIsoDay, toIsoDay } from "../format";
import type { CalendarItem, CalendarResponse, TaskBrief } from "../types";
import "../project-management.css";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TASK_STATUSES = ["todo", "in_progress", "in_review", "completed", "cancelled"];
const MAX_ITEMS_PER_DAY = 3;

function startOfMonth(value: Date) {
  return new Date(value.getFullYear(), value.getMonth(), 1);
}

// Monday on or before the 1st, so the grid always begins on a Monday.
function gridStart(month: Date) {
  const offset = (month.getDay() + 6) % 7;
  return new Date(month.getFullYear(), month.getMonth(), 1 - offset);
}

function itemHref(item: CalendarItem) {
  return item.kind === "task" ? `/projects/tasks/${item.id}` : `/projects/list/${item.id}`;
}

function TaskLine({ task }: { task: TaskBrief }) {
  return <li>
    <Link to={`/projects/tasks/${task.id}`}><strong>{task.title}</strong><small>{task.project_name} · {formatDay(task.due_date)}</small></Link>
  </li>;
}

export default function CalendarPage() {
  const [month, setMonth] = useState(() => startOfMonth(new Date()));
  const [projectId, setProjectId] = useState("");
  const [status, setStatus] = useState("");
  const [loadedData, setData] = useState<CalendarResponse>();
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [loadError, setError] = useState("");
  const [clientToday] = useState(() => toIsoDay(new Date()));

  const start = useMemo(() => toIsoDay(gridStart(month)), [month]);
  const end = useMemo(() => addDays(start, 41), [start]);

  const requestKey = useMemo(() => ({ start, end, projectId, status }), [start, end, projectId, status]);
  const [completedRequest, setCompletedRequest] = useState<object | null>(null);
  const loading = completedRequest !== requestKey;
  const data = loading || loadError ? undefined : loadedData;
  const error = loading ? "" : loadError;

  useEffect(() => {
    const { start, end, projectId, status } = requestKey;
    let current = true;
    getCalendar({ start, end, ...(projectId ? { project_id: projectId } : {}), ...(status ? { status } : {}) })
      .then((result) => {
        if (!current) return;
        setData(result);
        setError("");
        setProjects((existing) => ({ ...existing, ...Object.fromEntries(result.items.map((item) => [item.project_id, item.project_name])) }));
      })
      .catch((caught) => { if (current) setError(getApiErrorMessage(caught, "The calendar could not be loaded. Check your access and try again.")); })
      .finally(() => { if (current) setCompletedRequest(requestKey); });
    return () => { current = false; };
  }, [requestKey]);

  const itemsByDay = useMemo(() => {
    const map: Record<string, CalendarItem[]> = {};
    (data?.items ?? []).forEach((item) => { (map[item.date] ??= []).push(item); });
    return map;
  }, [data]);

  const days = useMemo(() => Array.from({ length: 42 }, (_, index) => addDays(start, index)), [start]);
  const today = data?.today ?? clientToday;
  const monthLabel = month.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  const hasAnyItems = (data?.items.length ?? 0) > 0;

  return <section className="pm-page">
    <PageHeader title="Calendar" description={`Task and project deadlines. Today is ${formatDay(today)} in company time.`} />

    <div className="pm-calendar-toolbar">
      <div className="pm-calendar-nav">
        <button className="pm-secondary" type="button" onClick={() => setMonth((value) => new Date(value.getFullYear(), value.getMonth() - 1, 1))}>Previous</button>
        <button className="pm-secondary" type="button" onClick={() => setMonth(startOfMonth(new Date()))}>Today</button>
        <button className="pm-secondary" type="button" onClick={() => setMonth((value) => new Date(value.getFullYear(), value.getMonth() + 1, 1))}>Next</button>
        <h2 className="pm-calendar-title" aria-live="polite">{monthLabel}</h2>
      </div>
      <div className="pm-calendar-filters">
        <label>Project<select value={projectId} onChange={(event) => setProjectId(event.target.value)}><option value="">All projects</option>{Object.entries(projects).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <label>Task status<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">All statuses</option>{TASK_STATUSES.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select></label>
      </div>
    </div>
    <p className="pm-legend"><span className="pm-dot pm-dot-task" /> Task due <span className="pm-dot pm-dot-project" /> Project due</p>

    {error && <p className="pm-error" role="alert">{error}</p>}

    <div className="pm-calendar-layout">
      <div className="pm-calendar-grid-wrap" role="region" aria-label="Monthly calendar" tabIndex={0} aria-busy={loading}>
        <div className="pm-calendar-grid pm-calendar-head" role="row">{WEEKDAYS.map((day) => <div key={day} role="columnheader">{day}</div>)}</div>
        <div className="pm-calendar-grid" role="grid" aria-label={`${monthLabel} deadlines`}>
          {days.map((day) => {
            const items = itemsByDay[day] ?? [];
            const inMonth = parseIsoDay(day).getMonth() === month.getMonth();
            const isToday = day === today;
            return <div key={day} role="gridcell" className={`pm-calendar-day${inMonth ? "" : " pm-calendar-muted"}${isToday ? " pm-calendar-today" : ""}`}>
              <span className="pm-calendar-date">{parseIsoDay(day).getDate()}</span>
              {items.slice(0, MAX_ITEMS_PER_DAY).map((item) => <Link key={`${item.kind}-${item.id}`} to={itemHref(item)} className={`pm-calendar-item pm-calendar-${item.kind}`} title={`${item.title} · ${item.project_name}`}>
                {item.title}
              </Link>)}
              {items.length > MAX_ITEMS_PER_DAY && <span className="pm-calendar-more">+{items.length - MAX_ITEMS_PER_DAY} more</span>}
            </div>;
          })}
        </div>
        {loading && <p className="pm-state pm-calendar-loading">Loading deadlines…</p>}
        {!loading && !error && !hasAnyItems && <p className="pm-empty pm-calendar-empty">No deadlines in this view. Try another month or clear the filters.</p>}
      </div>

      <aside className="pm-calendar-side">
        <section className="pm-panel">
          <h2>Overdue</h2>
          {data && data.overdue.length > 0 ? <ul className="pm-compact-list">{data.overdue.map((task) => <TaskLine key={task.id} task={task} />)}</ul> : <p className="pm-state">Nothing is overdue.</p>}
        </section>
        <section className="pm-panel">
          <h2>Upcoming (7 days)</h2>
          {data && data.upcoming.length > 0 ? <ul className="pm-compact-list">{data.upcoming.map((task) => <TaskLine key={task.id} task={task} />)}</ul> : <p className="pm-state">No open tasks are due in the next seven days.</p>}
        </section>
      </aside>
    </div>
  </section>;
}
