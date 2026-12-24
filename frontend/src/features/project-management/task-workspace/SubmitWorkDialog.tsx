import { useEffect, useState } from "react";
import { usePermissions } from "../../authorization/PermissionContext";
import { addSubmissionFile, addSubmissionLink, createTaskSubmissionDraft, removeSubmissionFile,
  removeSubmissionLink, submitTaskSubmission, updateTaskSubmission } from "../api";
import type { EvidenceType, SubmissionPolicySnapshot, TaskSubmission } from "../types";
import type { FormProps } from "./forms";
import { failure } from "./client";
import { Dialog, FileRow } from "./shared";

const formats = {
  image: ".jpg,.jpeg,.png,.webp",
  document: ".pdf,.docx,.xlsx,.csv,.txt",
  video: ".mp4,.webm",
};
const names = { description: "Work description", image: "Image", document: "Document", video: "Video", external_link: "HTTPS link" };
const mb = (bytes: number) => Math.round(bytes / 1048576 * 100) / 100 + " MB";

export function Requirements({ policy, draft, text = "", files }: {
  policy: SubmissionPolicySnapshot; draft?: TaskSubmission; text?: string; files: boolean;
}) {
  const present = new Set<EvidenceType>(draft?.attachments.map(file => file.evidence_type));
  if (draft?.links.length) present.add("external_link");
  if (text.trim() && Array.from(text.trim()).length >= policy.minimum_description_length) present.add("description");
  const optional = policy.allowed_evidence_types.filter(type => !policy.required_evidence_types.includes(type));
  function indicator(types: EvidenceType[], minimum: number) {
    if (!draft) return "";
    if (new Set(types.filter(type => present.has(type))).size >= minimum) return "✓ ";
    if (!files && types.some(type => type in formats)) return "Checked on submit · ";
    return "○ ";
  }
  return <div className="tw-requirements">
    <strong>{policy.name || "System default"}</strong>
    <small>{policy.source || "System"} policy · {policy.review_required ? "Reviewer approval required" : "No review required"}</small>
    {policy.required_evidence_types.map(type => <span key={type}>{indicator([type], 1)}{names[type]} required</span>)}
    {policy.requirement_groups.map((group, i) => <span key={i}>{indicator(group.types, group.minimum)}
      Provide {group.minimum} of {group.types.map(type => names[type]).join(", ")}</span>)}
    {policy.allowed_evidence_types.includes("description") && policy.minimum_description_length > 0 &&
      <span>Minimum {policy.minimum_description_length} characters for a description</span>}
    {optional.length > 0 && <small>Other allowed evidence · {optional.map(type => names[type]).join(", ")}</small>}
  </div>;
}

export function SubmitWorkDialog({ summary, close, done }: FormProps) {
  const { hasPermission } = usePermissions();
  const [draft, setDraft] = useState<TaskSubmission>();
  const [text, setText] = useState("");
  const [link, setLink] = useState("");
  const [progress, setProgress] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [attempt, setAttempt] = useState(0);
  // Files from one selection that were not saved because an earlier upload failed, starting with the failed one.
  const [queued, setQueued] = useState<{ type: keyof typeof formats; files: File[] }>();
  const canLink = hasPermission("project_management.submissions.create");
  const upload = hasPermission("project_management.attachments.upload");
  const id = summary.task.id;

  useEffect(() => {
    let current = true;
    // StrictMode can unmount before the first user-initiated request starts.
    const timer = setTimeout(() => {
      createTaskSubmissionDraft(id).then(value => {
        if (current) { setDraft(value); setText(value.description); }
      }).catch(e => { if (current) setError(failure(e)); });
    }, 0);
    return () => { current = false; clearTimeout(timer); };
  }, [id, attempt]);

  async function run(operation: (value: TaskSubmission) => Promise<void>) {
    if (!draft || busy || uncertain) return;
    setBusy(true); setSaved(false); setError("");
    try { await operation(draft); }
    catch (e) {
      const status = (e as { response?: { status: number } }).response?.status;
      setUncertain(!status || status >= 500);
      setError(failure(e));
    } finally { setProgress(undefined); setBusy(false); }
  }

  async function save(value: TaskSubmission, submit: boolean) {
    if (value.description !== text) {
      const updated = await updateTaskSubmission(value.id, text);
      setDraft(updated); setText(updated.description);
    }
    if (submit) { await submitTaskSubmission(value.id); done(); }
    else setSaved(true);
  }

  function uploadAll(type: keyof typeof formats, files: File[]) {
    setQueued(undefined);
    void run(async value => {
      for (let index = 0; index < files.length; index++) {
        setProgress(0);
        try {
          setDraft(await addSubmissionFile(value.id, type, files[index], setProgress));
        } catch (e) {
          setQueued({ type, files: files.slice(index) });
          throw e;
        }
      }
    });
  }

  const policy = draft?.policy_snapshot;
  const dirty = !!link || !!queued || (!!draft && draft.description !== text);
  return <Dialog title={draft ? "Submit work · Version " + draft.version : "Submit work"}
    close={close} busy={busy} dirty={dirty} variant="tw-wide">
    {!draft && !error && <p role="status">Opening draft…</p>}
    {draft && policy && <fieldset disabled={busy || uncertain} className="tw-body">
      <Requirements policy={policy} draft={draft} text={text} files={summary.actions.files} />
      {policy.allowed_evidence_types.includes("description") && <label>Work description
        <textarea rows={5} maxLength={50000} value={text} onChange={e => { setText(e.target.value); setSaved(false); }} />
        <small>{Array.from(text.trim()).length} characters</small>
      </label>}
      {upload && policy.allowed_evidence_types.some(type => type in formats) && <>
        <small>Up to {policy.maximum_attachment_count} files · {mb(summary.aggregate_limit)} total. Files and links are saved immediately.</small>
        <div className="tw-upload">
          {(Object.keys(formats) as (keyof typeof formats)[]).filter(type => policy.allowed_evidence_types.includes(type)).map(type =>
            <label key={type}>{names[type]} · {mb(policy.maximum_file_size_bytes[type])}
              <input type="file" multiple accept={formats[type]} onChange={e => {
                const files = Array.from(e.target.files || []);
                e.target.value = "";
                if (files.length) uploadAll(type, files);
              }} />
            </label>)}
        </div>
      </>}
      {queued && !uncertain && <div className="tw-notice-box" role="status">
        <span>Not uploaded: {queued.files.map(file => file.name).join(", ")}</span>
        <button type="button" className="pm-secondary" onClick={() => uploadAll(queued.type, queued.files)}>Retry upload</button>
        <button type="button" className="pm-link-button" onClick={() => setQueued(undefined)}>Skip these files</button>
      </div>}
      {progress !== undefined && <progress aria-label="Uploading evidence" value={progress} max={100} />}
      {draft.attachments.map(file => <FileRow key={file.id} file={file}>
        {hasPermission("project_management.attachments.remove_draft") && <button className="pm-link-button"
          onClick={() => void run(async value => {
            await removeSubmissionFile(file.id);
            setDraft({ ...value, attachments: value.attachments.filter(item => item.id !== file.id) });
          })}>Remove</button>}
      </FileRow>)}
      {canLink && policy.allowed_evidence_types.includes("external_link") && <div className="pm-add-member">
        <label>External link<input type="url" placeholder="https://" value={link} onChange={e => setLink(e.target.value)} /></label>
        <button className="pm-secondary" disabled={!link.trim()} onClick={() => void run(async value => {
          const created = await addSubmissionLink(value.id, link.trim());
          setDraft({ ...value, links: [...value.links, created] }); setLink("");
        })}>Add link</button>
      </div>}
      {draft.links.map(item => <div key={item.id} className="pm-evidence-row">
        <a className="tw-link" href={item.url} target="_blank" rel="noreferrer">{item.url}</a>
        {canLink && <button className="pm-link-button" onClick={() => void run(async value => {
          await removeSubmissionLink(item.id);
          setDraft({ ...value, links: value.links.filter(other => other.id !== item.id) });
        })}>Remove</button>}
      </div>)}
    </fieldset>}
    {error && <div role="alert" className="pm-error">{error}
      {!draft && <button className="pm-secondary" onClick={() => { setError(""); setAttempt(n => n + 1); }}>Retry</button>}
      {uncertain && <button className="pm-secondary" onClick={close}>Close and check saved work</button>}
    </div>}
    {saved && <small role="status">Draft saved</small>}
    <footer className="tw-footer">
      <button className="pm-secondary" disabled={busy} onClick={() => { if (!dirty || confirm("Close without saving the description or link you typed? Saved files and links stay in the draft.")) close(); }}>Close</button>
      <button className="pm-secondary" disabled={!draft || busy || uncertain} onClick={() => void run(value => save(value, false))}>Save draft</button>
      {summary.actions.submit && <button className="pm-primary" disabled={!draft || busy || uncertain || !!link || !!queued}
        onClick={() => void run(value => save(value, true))}>Submit work</button>}
    </footer>
  </Dialog>;
}
