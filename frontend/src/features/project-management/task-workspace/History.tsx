import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import type { TaskComment } from "../types";
import { base, dateTime, useRead, type EventRow, type Result, type Section, type Version } from "./client";
import { CommentRow, Dialog, FileRow, Loading, ReviewOverlay, VersionLink, VersionRow } from "./shared";

const filters = {
  submissions: ["status", "page"],
  reviews: ["decision", "version", "page"],
  comments: ["files", "cursor"],
  activity: ["event", "version", "cursor"],
};
const common = ["person", "search", "start", "end", "oldest"];
const names = { submissions: "Submissions", reviews: "Reviews", comments: "Comments", activity: "Activity" };
const people = { submissions: "Submitter", reviews: "Reviewer", comments: "Author", activity: "Actor" };
const hints = { submissions: "Work description", reviews: "Feedback", comments: "Comment text", activity: "Activity type" };

function EventDrawer({ taskId, target, close }: { taskId: string; target: string; close: () => void }) {
  const read = useRead<EventRow>(base(taskId) + "activity/" + target + "/");
  const event = read.data;
  const evidence = !!(event?.note || event?.files?.length || event?.links?.length);
  return <Dialog title={event?.label || "Activity details"} close={close} variant="tw-drawer">
    <div className="tw-body">
      {!event ? <Loading {...read} /> : <>
        <dl className="tw-facts">
          <dt>By</dt><dd>{event.actor || "Not recorded"}</dd>
          <dt>When</dt><dd><time dateTime={event.timestamp}>{dateTime(event.timestamp)}</time></dd>
          {event.version && <><dt>Version</dt><dd>{event.version}</dd></>}
        </dl>
        {event.note && <><h3>{event.note[0]}</h3><p className="tw-text">{event.note[1]}</p></>}
        {!!event.files?.length && <><h3>Files</h3>
          {event.files.map(file => <FileRow key={file.id} file={file} comment={event.source === "comment"} />)}</>}
        {!!event.links?.length && <><h3>Links</h3>{event.links.map(url =>
          <p key={url}><a className="tw-link" href={url} target="_blank" rel="noreferrer noopener">{url}</a></p>)}</>}
        {event.fields?.length ? <div className="tw-scroll" role="region" tabIndex={0} aria-label="Recorded changes">
          <table className="tw-table">
            <thead><tr><th scope="col">Field</th><th scope="col">Previous</th><th scope="col">New</th></tr></thead>
            <tbody>{event.fields.map(([name, before, after]) =>
              <tr key={name}><th scope="row">{name}</th><td>{before ?? "Not recorded"}</td><td>{after ?? "Not recorded"}</td></tr>)}</tbody>
          </table></div> : !evidence && <p className="tw-muted">No further details were recorded for this event.</p>}
        {event.submission && event.version && <p><VersionLink taskId={taskId} id={event.submission}>Open version {event.version}</VersionLink></p>}
      </>}
    </div>
  </Dialog>;
}

type Row = TaskComment | EventRow | Version;

export function History({ taskId, section, generation, resume, changed, compose, canComment, files }: {
  taskId: string; section: Section; generation: number; resume?: () => void; changed: () => void;
  compose?: () => void; canComment: boolean; files: boolean;
}) {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("search") || "");
  const [person, setPerson] = useState(params.get("person") || "");
  const [showFilters, setShowFilters] = useState(false);
  const cursor = section === "comments" || section === "activity";
  const pageKey = cursor ? "cursor" : "page";
  const query = new URLSearchParams();
  for (const key of [...common, ...filters[section]]) {
    const value = params.get(key);
    if (value) query.set(key, value);
  }
  const applied = [...common, ...filters[section]].filter(key => key !== pageKey && params.get(key)).length;
  const read = useRead<Result<Row>>(base(taskId) + section + "/?" + query, generation);
  const page = read.data;
  const target = params.get("detail");
  const heading = useRef<HTMLHeadingElement>(null);
  const paging = useRef(false);
  useEffect(() => {
    if (page && paging.current) {
      heading.current?.focus();
      heading.current?.scrollIntoView({ block: "start" });
      paging.current = false;
    }
  }, [page]);

  function update(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (key !== pageKey && key !== "detail") next.delete(pageKey);
    if (key === pageKey) paging.current = true;
    if (value) next.set(key, value); else next.delete(key);
    setParams(next);
  }
  useEffect(() => {
    if (search === (params.get("search") || "") && person === (params.get("person") || "")) return;
    const timer = setTimeout(() => {
      const next = new URLSearchParams(params);
      next.delete(pageKey);
      if (search) next.set("search", search); else next.delete("search");
      if (person) next.set("person", person); else next.delete("person");
      setParams(next, { replace: true });
    }, 300);
    return () => clearTimeout(timer);
  }, [search, person, params, setParams, pageKey]);

  function field(key: string) {
    return { value: params.get(key) || "", onChange: (e: { target: { value: string } }) => update(key, e.target.value) };
  }
  const close = () => update("detail", "");
  const label = (row: EventRow) => row.label + (row.version ? " · version " + row.version : "");
  return <section className="pm-panel tw-history" aria-labelledby={"tw-" + section}>
    <div className="tw-title">
      <h2 id={"tw-" + section} ref={heading} tabIndex={-1}>{names[section]}
        {page?.count !== undefined && <span className="tw-count">{page.count}</span>}</h2>
      <div className="tw-title-actions">
        <button className="pm-secondary tw-filter-toggle" aria-expanded={showFilters} aria-controls={"tw-filter-" + section}
          onClick={() => setShowFilters(!showFilters)}>Filters{applied ? " (" + applied + " applied)" : ""}</button>
        {compose && <button className="pm-primary" onClick={compose}>New comment</button>}
      </div>
    </div>
    <div className="tw-filter" id={"tw-filter-" + section} data-open={showFilters || undefined}>
      <label>Search<input type="search" maxLength={100} value={search} onChange={e => setSearch(e.target.value)}
        placeholder={hints[section]} /></label>
      <label>{people[section]}
        <input type="search" placeholder="Name" maxLength={100} value={person} onChange={e => setPerson(e.target.value)} /></label>
      {section === "submissions" && <label>Status<select {...field("status")}>
        <option value="">All versions</option><option value="draft">Draft</option><option value="submitted">Submitted</option>
      </select></label>}
      {section === "reviews" && <label>Decision<select {...field("decision")}>
        <option value="">All decisions</option><option value="approved">Approved</option><option value="changes_requested">Changes requested</option>
      </select></label>}
      {section === "comments" && <label>Attachments<select {...field("files")}>
        <option value="">All comments</option><option value="true">With files</option><option value="false">Without files</option>
      </select></label>}
      {section === "activity" && <label>Type<select {...field("event")}>
        <option value="">All events</option><option value="task.assigned">Assigned task</option><option value="task.reassigned">Reassigned task</option>
        <option value="reviewer.reassigned">Changed reviewer</option><option value="policy.task_assigned">Assigned submission policy</option>
        {canComment && <option value="comment.added">Added a comment</option>}
        <option value="submission.draft_created">Opened a draft</option><option value="submission.submitted">Submitted work</option>
        <option value="submission.approved">Approved work</option><option value="submission.changes_requested">Requested changes</option>
        {files && <><option value="submission.evidence_added">Added evidence</option><option value="submission.evidence_removed">Removed evidence</option></>}
        <option value="submission.link_added">Added a link</option><option value="submission.link_removed">Removed a link</option>
      </select></label>}
      {filters[section].includes("version") && <label>Version<input type="number" min={1} inputMode="numeric" {...field("version")} /></label>}
      <label>From<input type="date" {...field("start")} /></label>
      <label>To<input type="date" {...field("end")} /></label>
      <label>Order<select {...field("oldest")}><option value="">Newest first</option><option value="true">Oldest first</option></select></label>
      {applied > 0 && <button className="pm-link-button" onClick={() => { setSearch(""); setPerson(""); setParams({ tab: section }); }}>Clear filters</button>}
    </div>
    <div aria-busy={!page} aria-live="polite">
      {!page ? <Loading {...read} /> : <>
        {!page.results.length && <p className="pm-empty">{applied ? "No records match these filters." : "Nothing here yet."}</p>}
        <div className="tw-list">
          {page.results.map(row => {
            if ("body" in row) return <CommentRow key={row.id} comment={row} />;
            if ("source" in row) return <article className="tw-entry tw-event" key={row.source + row.id}>
              <div className="tw-entry-body">
                <p className="tw-entry-head"><strong>{row.actor || "Not recorded"}</strong> {label(row).toLowerCase()}</p>
                <time className="tw-meta" dateTime={row.timestamp}>{dateTime(row.timestamp)}</time>
              </div>
              <div className="tw-entry-actions">
                <button className="pm-link-button" aria-label={"Details: " + label(row)}
                  onClick={() => update("detail", row.source + "/" + row.id)}>Details</button>
              </div>
            </article>;
            return <VersionRow taskId={taskId} key={row.id} row={row} review={section === "reviews"} resume={resume}
              inspect={section === "reviews" ? () => update("detail", String(row.id)) : undefined} />;
          })}
        </div>
        {(page.next || page.previous) && <nav className="pm-pagination" aria-label={names[section] + " pages"}>
          {page.previous && <button className="pm-secondary" onClick={() => update(pageKey, page.previous!)}>
            {cursor ? (params.has("oldest") ? "Load older" : "Load newer") : "Previous"}</button>}
          {!cursor && <span>Page {params.get("page") || 1} of {Math.max(1, Math.ceil((page.count || 0) / 25))}</span>}
          {page.next && <button className="pm-secondary" onClick={() => update(pageKey, page.next!)}>
            {cursor ? (params.has("oldest") ? "Load newer" : "Load older") : "Next"}</button>}
        </nav>}
      </>}
    </div>
    {target && section === "reviews" && /^[1-9]\d*$/.test(target) &&
      <ReviewOverlay taskId={taskId} id={Number(target)} close={close} done={changed} inspect />}
    {target && section === "activity" && /^(audit|comment|task\.assigned|task\.reassigned)\/[1-9]\d*$/.test(target) &&
      <EventDrawer taskId={taskId} target={target} close={close} />}
  </section>;
}
