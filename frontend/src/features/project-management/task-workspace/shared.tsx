import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import FormDialog from "../../../shared/components/FormDialog";
import { decideSubmission, downloadSubmissionFile, downloadTaskCommentFile, getTaskCommentFileBlob } from "../api";
import EvidenceActions from "../components/EvidenceActions";
import type { TaskSubmission, TaskComment, TaskCommentAttachment, TaskSubmissionAttachment } from "../types";
import { base, dateTime, decisionName, failure, taskPath, useRead, type Detail, type Version } from "./client";

export function Loading({ error, refresh }: { error?: string; refresh: () => void }) {
  return error ? <div role="alert" className="pm-error">{error} <button className="pm-secondary" onClick={refresh}>Retry</button></div>
    : <div className="tw-loading" role="status">Loading…</div>;
}

export function Dialog({ title, close, busy, dirty, children, variant = "" }: {
  title: string; close: () => void; busy?: boolean; dirty?: boolean; children: ReactNode; variant?: string;
}) {
  function dismiss() {
    if (!busy && (!dirty || window.confirm("Discard unsaved changes?"))) close();
  }
  return <FormDialog title={title} className={"pm-dialog tw-dialog " + variant} busy={busy} onClose={dismiss}>
    <button type="button" className="tw-close" aria-label="Close" disabled={busy} onClick={dismiss}>×</button>
    {children}
  </FormDialog>;
}

export function FileRow({ file, comment = false, children }: {
  file: TaskCommentAttachment | TaskSubmissionAttachment; comment?: boolean; children?: ReactNode;
}) {
  const [error, setError] = useState("");
  return <div className="pm-evidence-row">
    <span>{file.original_filename} <small>{Math.ceil(file.file_size / 1024)} KB</small></span>
    <EvidenceActions file={file} loadBlob={comment ? getTaskCommentFileBlob : undefined}
      onDownload={(id, name) => {
        setError("");
        void (comment ? downloadTaskCommentFile : downloadSubmissionFile)(id, name).catch(e => setError(failure(e)));
      }} />
    {children}
    {error && <small role="alert">{error}</small>}
  </div>;
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return (parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : parts[0]?.slice(0, 2) || "?").toUpperCase();
}

export function CommentRow({ comment, clamp = false }: {
  comment: Pick<TaskComment, "author_name" | "body" | "created_at"> & Partial<TaskComment>; clamp?: boolean;
}) {
  const author = comment.author_name || "Former member";
  return <article className="tw-entry tw-comment">
    <span className="tw-avatar" aria-hidden="true">{initials(author)}</span>
    <div className="tw-entry-body">
      <p className="tw-entry-head"><strong>{author}</strong> <time className="tw-meta" dateTime={comment.created_at}>{dateTime(comment.created_at)}</time></p>
      {comment.body && <p className={"tw-text" + (clamp ? " tw-clamp" : "")}>{comment.body}</p>}
      {comment.attachments?.map(file => <FileRow key={file.id} file={file} comment />)}
    </div>
  </article>;
}

export function VersionLink({ taskId, id, children }: { taskId: string; id: number; children: ReactNode }) {
  const location = useLocation();
  return <Link className="tw-link" to={taskPath(taskId) + "/submissions/" + id}
    state={{ origin: location.pathname + location.search }}
    onClick={e => {
      const row = e.currentTarget.closest<HTMLElement>("[data-version]");
      if (row) window.history.replaceState({ ...window.history.state, twAnchor: row.dataset.version }, "");
    }}>{children}</Link>;
}

export function VersionRow({ taskId, row, review, inspect, resume }: {
  taskId: string; row: Version; review?: boolean; inspect?: () => void; resume?: () => void;
}) {
  const anchor = useRef<HTMLElement>(null);
  useEffect(() => {
    if (String(row.id) === window.history.state?.twAnchor) {
      anchor.current?.scrollIntoView({ block: "center" });
      anchor.current?.querySelector("a")?.focus({ preventScroll: true });
      window.history.replaceState({ ...window.history.state, twAnchor: undefined }, "");
    }
  }, [row.id]);
  const state = row.decision ? decisionName(row.decision) : row.status === "draft" ? "Draft" : "Awaiting decision";
  const when = (review && row.decided_at) || row.submitted_at;
  const count = (n: number, word: string) => n + " " + word + (n === 1 ? "" : "s");
  return <article className="tw-entry" ref={anchor} data-version={row.id}>
    <div className="tw-entry-body">
      <p className="tw-entry-head"><strong>Version {row.version}</strong>{" "}
        <span className={"tw-tag tw-" + (row.decision || row.status)}>{state}</span></p>
      <p className="tw-meta">{(review ? row.reviewer : row.submitter) || "Former member"} · {when ? dateTime(when) : "Not submitted"}</p>
      {row.excerpt && <p className="tw-text tw-clamp">{row.excerpt}</p>}
      {!review && <p className="tw-meta">{row.files !== undefined && count(row.files, "file") + " · "}{count(row.links, "link")}</p>}
    </div>
    <div className="tw-entry-actions">
      {row.status === "draft" && resume && <button className="pm-link-button" onClick={resume}>Continue draft</button>}
      {inspect ? <button className="pm-link-button" onClick={inspect}>View review</button>
        : <VersionLink taskId={taskId} id={row.id}>View details</VersionLink>}
    </div>
  </article>;
}

export function SubmissionBody({ row }: { row: TaskSubmission }) {
  const groups = (["image", "video", "document"] as const)
    .map(type => [type, row.attachments.filter(file => file.evidence_type === type)] as const)
    .filter(([, files]) => files.length);
  const titles = { image: "Images", video: "Videos", document: "Documents" };
  return <>
    <h3>Work description</h3>
    <p className="tw-text">{row.description || <span className="tw-muted">No written description.</span>}</p>
    {groups.map(([type, files]) => <div key={type}><h3>{titles[type]}</h3>
      {files.map(file => <FileRow key={file.id} file={file} />)}</div>)}
    {row.links.length > 0 && <><h3>External links</h3>
      {row.links.map(link => <p key={link.id}><a className="tw-link" href={link.url} target="_blank" rel="noreferrer noopener">{link.url}</a></p>)}</>}
  </>;
}

export function ReviewDialog({ row, close, done }: { row: TaskSubmission; close: () => void; done: () => void }) {
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [stale, setStale] = useState(false);
  const missing = !feedback.trim();
  async function decide(decision: "approved" | "changes_requested") {
    if (busy || stale) return;
    setBusy(true); setError("");
    try {
      await decideSubmission(row.id, { decision, feedback: feedback.trim(), version: row.version });
      done();
    } catch (e) {
      const response = (e as { response?: { status: number; data?: object } }).response;
      // Only a feedback validation error can be corrected here; anything else means the state moved on.
      const correctable = response?.status === 400 && !!response.data && "feedback" in response.data;
      setStale(!correctable);
      setError(response ? failure(e) : "The decision may have been recorded. Reload to check before trying again.");
    } finally { setBusy(false); }
  }
  return <Dialog title={"Review work · Version " + row.version} close={close} busy={busy} dirty={!!feedback && !stale}>
    <div className="tw-body">
      <SubmissionBody row={row} />
      <label>Feedback <small>Required to request changes · {Array.from(feedback).length}/5000</small>
        <textarea rows={4} maxLength={5000} value={feedback} aria-invalid={!!error && !stale}
          onChange={e => setFeedback(e.target.value)} />
      </label>
      {stale && feedback && <small>Your unsent feedback stays here so you can copy it.</small>}
      {error && <p role="alert" className="pm-error">{error}</p>}
    </div>
    <footer className="tw-footer">
      {stale ? <button className="pm-primary" onClick={done}>Close and reload</button> : <>
        <button className="pm-secondary" disabled={busy} onClick={() => { if (!feedback || confirm("Discard feedback?")) close(); }}>Cancel</button>
        <button className="pm-secondary" disabled={busy || missing} title={missing ? "Add feedback to request changes" : undefined}
          onClick={() => void decide("changes_requested")}>Request changes</button>
        <button className="pm-primary" disabled={busy} onClick={() => void decide("approved")}>{busy ? "Saving…" : "Approve"}</button>
      </>}
    </footer>
  </Dialog>;
}

export function ReviewOverlay({ taskId, id, close, done, inspect = false }: {
  taskId: string; id: number; close: () => void; done: () => void; inspect?: boolean;
}) {
  const read = useRead<Detail>(base(taskId) + "submissions/" + id + "/");
  const row = read.data;
  if (!row) return <Dialog title="Review" variant={inspect ? "tw-drawer" : ""} close={close}><Loading {...read} /></Dialog>;
  if (!inspect && row.can_decide) return <ReviewDialog row={row} close={close} done={done} />;
  return <Dialog title={"Review · Version " + row.version} variant="tw-drawer" close={close}>
    <div className="tw-body">
      {row.review ? <>
        <p><span className={"tw-tag tw-" + row.review.decision}>{decisionName(row.review.decision)}</span></p>
        <dl className="tw-facts">
          <dt>Reviewer</dt><dd>{row.reviewer || "Former member"}</dd>
          <dt>Decided</dt><dd>{dateTime(row.review.decided_at)}</dd>
        </dl>
        <h3>Feedback</h3>
        <p className="tw-text">{row.review.feedback || <span className="tw-muted">No feedback provided.</span>}</p>
      </> : <p className="tw-muted">This version is no longer awaiting your decision.</p>}
      {row.attachments.length > 0 && <h3>Evidence</h3>}
      {row.attachments.map(file => <FileRow key={file.id} file={file} />)}
      <p><VersionLink taskId={taskId} id={row.id}>Open version {row.version}</VersionLink></p>
    </div>
  </Dialog>;
}
