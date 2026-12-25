import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { addTaskComment, getSubmissionPolicies, setTaskSubmissionPolicy } from "../api";
import type { SubmissionPolicy } from "../types";
import { base, failure, saveChanges, useRead, type Summary } from "./client";
import { Dialog, Loading } from "./shared";

export interface FormProps { summary: Summary; close: () => void; done: (message?: string) => void }

type Person = { id: number; name: string };
function MemberPicker({ taskId, field, value, change, subject }: {
  taskId: string; field: "assignee" | "reviewer" | "policy"; value: Person;
  change: (person: Person) => void; subject?: number;
}) {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [after, setAfter] = useState(0);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => { setSearch(query); setAfter(0); }, 300);
    return () => clearTimeout(timer);
  }, [query]);
  const params = new URLSearchParams({ field, search });
  if (subject) params.set("subject", String(subject));
  if (after) params.set("after", String(after));
  const read = useRead<{ results: Person[]; next: number | null }>(open ? base(taskId) + "people/?" + params : "");
  const label = field === "assignee" ? "Assignee" : "Reviewer";
  return <div className="tw-picker">
    <button type="button" className="pm-secondary" aria-expanded={open} onClick={() => setOpen(!open)}>
      {label} · {value.name || "Select member"} ▾
    </button>
    {open && <div className="tw-options" role="group" aria-label={"Eligible " + label.toLowerCase() + "s"} onKeyDown={e => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setOpen(false); }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const items = Array.from(e.currentTarget.querySelectorAll<HTMLElement>("input, button"));
        const index = items.indexOf(document.activeElement as HTMLElement);
        items[(index + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length]?.focus();
      }
    }}>
      <input type="search" autoFocus maxLength={100} placeholder={"Search " + label.toLowerCase()} aria-label={"Search " + label}
        value={query} onChange={e => setQuery(e.target.value)} />
      {!read.data ? <Loading {...read} /> : <>
        {!read.data.results.length && <p>No eligible members found.</p>}
        {read.data.results.map(person => <button key={person.id} type="button" onClick={() => { change(person); setOpen(false); }}>
          {person.name}
        </button>)}
        {after > 0 && <button type="button" onClick={() => setAfter(0)}>First results</button>}
        {read.data.next && <button type="button" onClick={() => setAfter(read.data?.next || 0)}>More results</button>}
      </>}
    </div>}
  </div>;
}

export function EditTaskDialog({ summary, close, done }: FormProps) {
  const navigate = useNavigate();
  const { task, actions } = summary;
  const [assignee, setAssignee] = useState({ id: task.assignee_membership_id, name: task.assignee_name });
  const [reviewer, setReviewer] = useState({ id: task.reviewer_membership_id || 0, name: task.reviewer_name || "" });
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [stale, setStale] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || stale) return;
    const fields = new FormData(event.currentTarget);
    const changes: Record<string, unknown> = {};
    if (actions.edit) {
      for (const key of ["title", "description", "priority", "start_date", "due_date"] as const) {
        const next = fields.get(key) || (key.endsWith("_date") ? null : "");
        if (task[key] !== next) changes[key] = next;
      }
      const start = String(fields.get("start_date"));
      const end = String(fields.get("due_date"));
      if (start && end && start > end) return setError("Due date must be on or after the start date.");
    }
    if (assignee.id !== task.assignee_membership_id) changes.assignee_membership_id = assignee.id;
    if (reviewer.id && reviewer.id !== task.reviewer_membership_id) changes.reviewer_membership_id = reviewer.id;
    if (!Object.keys(changes).length) return close();
    setBusy(true);
    try {
      // 204: the change was saved but this task is no longer visible to you, so leave the workspace.
      if (await saveChanges(summary, changes)) done();
      else navigate("/projects/my-tasks", { replace: true });
    }
    catch (e) {
      setError(failure(e));
      setStale((e as {response?: {status: number}}).response?.status === 409);
    } finally { setBusy(false); }
  }
  return <Dialog title="Edit task" close={close} busy={busy} dirty={dirty}>
    <form className="pm-form" onSubmit={submit} onChange={() => setDirty(true)}>
      {actions.edit && <>
        <label>Title<input name="title" defaultValue={task.title} maxLength={200} required /></label>
        <label>Description<textarea rows={4} name="description" defaultValue={task.description} /></label>
        <label>Priority<select name="priority" defaultValue={task.priority}>
          {["low", "medium", "high", "urgent"].map(p => <option key={p} value={p}>{p}</option>)}
        </select></label>
        <div className="pm-form-row">
          <label>Start date<input type="date" name="start_date" defaultValue={task.start_date || ""} /></label>
          <label>Due date<input type="date" name="due_date" defaultValue={task.due_date || ""} /></label>
        </div>
      </>}
      {(actions.assignee || actions.reviewer) && <h3>People</h3>}
      {actions.assignee && <MemberPicker taskId={task.id} field="assignee" value={assignee} change={person => { setAssignee(person); setDirty(true); }} />}
      {actions.reviewer && <MemberPicker key={assignee.id} taskId={task.id} field="reviewer" subject={assignee.id}
        value={reviewer} change={person => { setReviewer(person); setDirty(true); }} />}
      {error && <p role="alert" className="pm-error">{error}</p>}
      <footer className="tw-footer">
        <button type="button" className="pm-secondary" disabled={busy} onClick={() => { if (!dirty || confirm("Discard unsaved changes?")) close(); }}>Cancel</button>
        {stale ? <button className="pm-secondary" type="button" onClick={() => { if (confirm("Discard edits and reload the task?")) done("Task reloaded with the latest values."); }}>Reload task</button>
          : <button className="pm-primary" disabled={busy}>Save changes</button>}
      </footer>
    </form>
  </Dialog>;
}

export function PolicyDialog({ summary, close, done }: FormProps) {
  const [policies, setPolicies] = useState<SubmissionPolicy[]>();
  const [policy, setPolicy] = useState(String(summary.task.submission_policy_id || ""));
  const [person, setPerson] = useState<Person>({ id: 0, name: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    getSubmissionPolicies({ active: "true" }).then(rows => { if (active) setPolicies(rows); })
      .catch(e => { if (active) setError(failure(e)); });
    return () => { active = false; };
  }, []);
  const chosen = policies?.find(p => p.id === Number(policy));
  async function assign() {
    setBusy(true);
    try { await setTaskSubmissionPolicy(summary.task.id, Number(policy) || null, person.id || null); done(); }
    catch (e) { setError(failure(e)); } finally { setBusy(false); }
  }
  return <Dialog title="Assign submission policy" close={close} busy={busy}>
    <label>Policy<select disabled={!policies} value={policy} onChange={e => { setPolicy(e.target.value); setPerson({ id: 0, name: "" }); }}>
      <option value="">Use inherited default</option>
      {policies?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
    </select></label>
    {chosen && <p>{chosen.review_required ? "Review required" : "No review required"}</p>}
    {summary.actions.directory && chosen?.review_required !== false &&
      <MemberPicker taskId={summary.task.id} field="policy" value={person} change={setPerson} />}
    {error && <p role="alert" className="pm-error">{error}</p>}
    <footer className="tw-footer"><button className="pm-primary" disabled={busy || !policies} onClick={() => void assign()}>Assign policy</button></footer>
  </Dialog>;
}

function LocalPreview({ file }: { file: File }) {
  const imageRef = useRef<HTMLImageElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const media = imageRef.current ?? videoRef.current;
    if (!media) return;

    const url = URL.createObjectURL(file);
    media.src = url;
    return () => {
      media.removeAttribute("src");
      URL.revokeObjectURL(url);
    };
  }, [file]);

  if (file.type.startsWith("image/")) return <img ref={imageRef} width={76} alt={file.name} />;
  if (file.type.startsWith("video/")) return <video ref={videoRef} width={140} controls />;
  return <small>{Math.ceil(file.size / 1024)} KB</small>;
}

export function CommentDialog({ summary, close, done }: FormProps) {
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function post() {
    if (busy) return;
    setBusy(true);
    try { await addTaskComment(summary.task.id, text.trim(), files); done(); }
    catch (e) { setError(failure(e)); } finally { setBusy(false); }
  }
  return <Dialog title="New comment" close={close} busy={busy} dirty={!!text || !!files.length}>
    <label>Comment<textarea rows={5} maxLength={2000} value={text} onChange={e => setText(e.target.value)} /></label>
    <label>Attach up to five files<input type="file" multiple accept=".jpg,.jpeg,.png,.webp,.pdf,.docx,.xlsx,.txt,.csv,.mp4,.webm"
      onChange={e => {
        const next = files.concat(Array.from(e.target.files || []));
        e.target.value = "";
        if (next.length > 5) return setError("Choose at most five files.");
        setError(""); setFiles(next);
      }} /></label>
    {files.map((file, index) => <div className="pm-evidence-row" key={index + file.name}>
      <LocalPreview file={file} /><span>{file.name}</span>
      <button className="pm-link-button" onClick={() => setFiles(files.filter((_, i) => i !== index))}>Remove</button>
    </div>)}
    {error && <p className="pm-error" role="alert">{error}</p>}
    <footer className="tw-footer"><button className="pm-primary" disabled={busy || (!text.trim() && !files.length)} onClick={() => void post()}>
      {busy ? "Posting…" : "Post comment"}
    </button></footer>
  </Dialog>;
}
