import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import PageHeader from "../../../shared/components/PageHeader";
import { ReviewDialog } from "../task-workspace/shared";
import { taskReadPermissions } from "../task-workspace/access";
import { usePermissions } from "../../authorization/usePermissions";
import { downloadSubmissionFile, getApiErrorMessage, getReviewQueue, getSubmission } from "../api";
import type { ReviewQueueItem, ReviewQueuePage, TaskSubmission } from "../types";
import EvidenceActions from "../components/EvidenceActions";
import "../project-management.css";

export default function TaskReviewsPage() {
  const [loadedData, setQueue] = useState<ReviewQueuePage>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [loadError, setError] = useState("");
  const [selectedItem, setSelectedItem] = useState<ReviewQueueItem>();
  const [submission, setSubmission] = useState<TaskSubmission>();
  const [reviewing, setReviewing] = useState(false);
  const { hasPermission, hasAnyPermission } = usePermissions();
  const [detailError, setDetailError] = useState("");

  const requestKey = useMemo(() => ({ page, appliedSearch, refreshKey }), [page, appliedSearch, refreshKey]);
  const [completedRequest, setCompletedRequest] = useState<object | null>(null);
  const loading = completedRequest !== requestKey;
  const queue = loading || loadError ? undefined : loadedData;
  const error = loading ? "" : loadError;

  useEffect(() => {
    const { page, appliedSearch } = requestKey;
    let current = true;
    getReviewQueue({ page: String(page), ...(appliedSearch ? { search: appliedSearch } : {}) })
      .then((value) => { if (current) { setQueue(value); setError(""); } })
      .catch((failure) => { if (current) setError(getApiErrorMessage(failure, "The review queue could not be loaded.")); })
      .finally(() => { if (current) setCompletedRequest(requestKey); });
    return () => { current = false; };
  }, [requestKey]);

  const [detailItem, setDetailItem] = useState(selectedItem);
  if (detailItem !== selectedItem) {
    setDetailItem(selectedItem);
    setSubmission(undefined);
    setDetailError("");
  }

  useEffect(() => {
    if (!selectedItem) return;
    let current = true;
    getSubmission(selectedItem.submission_id)
      .then((value) => { if (current) setSubmission(value); })
      .catch((failure) => { if (current) setDetailError(getApiErrorMessage(failure, "The submission could not be opened.")); });
    return () => { current = false; };
  }, [selectedItem]);

  function applySearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setAppliedSearch(search.trim());
  }

  async function download(id: number, filename: string) {
    setDetailError("");
    try {
      await downloadSubmissionFile(id, filename);
    } catch {
      setDetailError("Evidence could not be downloaded. Check access and try again.");
    }
  }

  return <section className="pm-page">
    <PageHeader title="Task Reviews" description="Submitted work waiting for a decision." breadcrumbs={[{ label: "My Tasks", to: "/projects/my-tasks" }]} />
    <form className="pm-toolbar" onSubmit={applySearch}>
      <label>Search<input type="search" value={search} maxLength={100} placeholder="Task, project or employee" onChange={(event) => setSearch(event.target.value)} /></label>
      <button className="pm-secondary" type="submit" disabled={loading}>Search</button>
    </form>
    {error && <p role="alert" className="pm-error">{error}</p>}
    <div className="pm-detail-grid">
      <section className="pm-panel">
        <h2>Pending reviews</h2>
        {loading ? <p className="pm-state">Loading reviews…</p> : queue?.results.length ? <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Pending reviews"><table className="pm-table">
          <thead><tr><th>Task</th><th>Project</th><th>Employee</th><th>Version</th><th>Submitted</th><th>Action</th></tr></thead>
          <tbody>{queue.results.map((item) => <tr key={item.submission_id}>
            <td><strong>{item.task_title}</strong><small>{item.task_code}</small></td>
            <td>{item.project_name}</td>
            <td>{item.employee_name}</td>
            <td>v{item.version}</td>
            <td>{new Date(item.submitted_at).toLocaleString()}</td>
            <td><button className="pm-link-button" onClick={() => setSelectedItem(item)}>{item.can_decide ? "Review" : "View"}</button></td>
          </tr>)}</tbody>
        </table></div> : <p className="pm-empty">No submissions are waiting for review.</p>}
        {queue && (queue.next || queue.previous) && <div className="pm-pagination">
          <button className="pm-secondary" disabled={page <= 1 || loading} onClick={() => setPage((value) => Math.max(1, value - 1))}>Previous</button>
          <span>{queue.count} pending</span>
          <button className="pm-secondary" disabled={!queue.next || loading} onClick={() => setPage((value) => value + 1)}>Next</button>
        </div>}
      </section>
      <section className="pm-panel">
        <h2>Submission</h2>
        {!selectedItem ? <p className="pm-state">Select a submission to review its evidence.</p>
          : !submission && detailError ? <p role="alert" className="pm-error">{detailError}</p>
          : !submission ? <p className="pm-state">Loading submission…</p>
          : <>
            <dl className="pm-facts">
              <dt>Task</dt><dd>{selectedItem.task_title} <small>{selectedItem.task_code}</small></dd>
              <dt>Project</dt><dd>{selectedItem.project_name}</dd>
              <dt>Employee</dt><dd>{selectedItem.employee_name}</dd>
              <dt>Version</dt><dd>v{submission.version}</dd>
              {hasAnyPermission(taskReadPermissions) && <><dt>Open task</dt><dd><Link to={`/projects/tasks/${selectedItem.task_id}`}>Open task workspace</Link></dd></>}
            </dl>
            <h3>Work description</h3>
            <p>{submission.description || "No written description was provided."}</p>
            <h3>Evidence</h3>
            {submission.attachments.length
              ? submission.attachments.map((file) => <div className="pm-evidence-row" key={file.id}>
                <span>{file.evidence_type}: {file.original_filename}</span>
                <EvidenceActions file={file} onDownload={(id, filename) => void download(id, filename)} />
              </div>)
              : hasPermission("project_management.attachments.view") && <p className="pm-empty">No files were attached.</p>}
            {submission.links.map((link) => <div className="pm-evidence-row" key={link.id}><a href={link.url} target="_blank" rel="noreferrer">{link.url}</a></div>)}
            {detailError && <p role="alert" className="pm-error">{detailError}</p>}
            {selectedItem.can_decide ? <>
              <button className="pm-primary" onClick={() => setReviewing(true)}>Review work</button>
              {reviewing && <ReviewDialog row={submission} close={() => setReviewing(false)}
                done={() => { setReviewing(false); setSelectedItem(undefined); setRefreshKey(key => key + 1); }} />}
            </> : <p className="pm-state">Only the assigned reviewer can approve or request changes for this submission.</p>}
          </>}
      </section>
    </div>
  </section>;
}
