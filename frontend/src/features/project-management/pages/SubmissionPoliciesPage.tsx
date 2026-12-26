import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import PageHeader from "../../../shared/components/PageHeader";
import { usePermissions } from "../../authorization/usePermissions";
import {
  createSubmissionPolicy, deactivateSubmissionPolicy, getSubmissionPolicies,
  setCompanyDefaultSubmissionPolicy, updateSubmissionPolicy,
} from "../api";
import type { EvidenceType, SubmissionPolicy } from "../types";
import "../project-management.css";

const types: { value: EvidenceType; label: string }[] = [
  { value: "description", label: "Written description" }, { value: "image", label: "Image or photograph" },
  { value: "document", label: "Document" }, { value: "video", label: "Video" },
  { value: "external_link", label: "External HTTPS link" },
];
const blank = {
  name: "", description: "", is_active: true, is_company_default: false,
  allowed_evidence_types: ["description"] as EvidenceType[],
  required_evidence_types: ["description"] as EvidenceType[],
  alternative_types: [] as EvidenceType[], minimum_description_length: 20,
  maximum_attachment_count: 10, maximum_image_size_bytes: 25 * 1024 * 1024,
  maximum_document_size_bytes: 25 * 1024 * 1024, maximum_video_size_bytes: 100 * 1024 * 1024,
  review_required: true, reviewer_rule: "project_manager" as "project_manager" | "explicitly_assigned",
};
type PolicyForm = typeof blank;

export default function SubmissionPoliciesPage() {
  const { hasPermission } = usePermissions();
  const [policies, setPolicies] = useState<SubmissionPolicy[]>([]);
  const [form, setForm] = useState<PolicyForm>(blank);
  const [editing, setEditing] = useState<number | null>(null);
  const [editorOpen, setEditorOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canCreate = hasPermission("project_management.policies.create");
  const canUpdate = hasPermission("project_management.policies.update");
  const canDeactivate = hasPermission("project_management.policies.deactivate");
  const canAssign = hasPermission("project_management.policies.assign");

  const [appliedSearch, setAppliedSearch] = useState("");
  // Only the most recent request may update the list, so a slow earlier search cannot overwrite a newer one.
  const latestRequest = useRef(0);
  const searchInput = useRef<HTMLInputElement>(null);
  const load = useCallback(async (term: string, inactive: boolean) => {
    const request = ++latestRequest.current;
    const rows = await getSubmissionPolicies({ ...(term ? { search: term } : {}), ...(inactive ? {} : { active: "true" }) });
    if (request === latestRequest.current) setPolicies(rows);
  }, []);
  async function refresh() {
    await load(appliedSearch, showInactive);
  }
  useEffect(() => {
    const timer = window.setTimeout(() => setAppliedSearch(search.trim()), 350);
    return () => window.clearTimeout(timer);
  }, [search]);
  useEffect(() => {
    const request = latestRequest.current + 1;
    load(appliedSearch, showInactive).catch(() => {
      if (request === latestRequest.current) setError("Submission policies could not be loaded.");
    });
  }, [appliedSearch, showInactive, load]);
  function clearSearch() {
    setSearch(""); setAppliedSearch("");
    searchInput.current?.focus();
  }
  function startEdit(policy?: SubmissionPolicy) {
    setEditing(policy?.id ?? null);
    setEditorOpen(true);
    setForm(policy ? {
      name: policy.name, description: policy.description, is_active: policy.is_active,
      is_company_default: policy.is_company_default, allowed_evidence_types: policy.allowed_evidence_types,
      required_evidence_types: policy.required_evidence_types, alternative_types: policy.requirement_groups[0]?.types || [],
      minimum_description_length: policy.minimum_description_length,
      maximum_attachment_count: policy.maximum_attachment_count,
      maximum_image_size_bytes: policy.maximum_image_size_bytes,
      maximum_document_size_bytes: policy.maximum_document_size_bytes,
      maximum_video_size_bytes: policy.maximum_video_size_bytes,
      review_required: policy.review_required, reviewer_rule: policy.reviewer_rule,
    } : blank);
    setError("");
  }
  function toggle(key: "allowed_evidence_types" | "required_evidence_types" | "alternative_types", value: EvidenceType) {
    setForm((current) => {
      const removing = current[key].includes(value);
      const next = { ...current, [key]: removing ? current[key].filter((item) => item !== value) : [...current[key], value] };
      if (key === "allowed_evidence_types" && removing) {
        next.required_evidence_types = next.required_evidence_types.filter((item) => item !== value);
        next.alternative_types = next.alternative_types.filter((item) => item !== value);
      }
      return next;
    });
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const payload = {
      ...form,
      requirement_groups: form.alternative_types.length ? [{ types: form.alternative_types, minimum: 1 }] : [],
    };
    try {
      if (editing) await updateSubmissionPolicy(editing, payload);
      else await createSubmissionPolicy(payload);
      setEditing(null); setEditorOpen(false); setForm(blank); await refresh();
    } catch (failure) {
      const data = (failure as { response?: { data?: Record<string, unknown> } }).response?.data;
      setError(data ? Object.entries(data).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" · ") : "Policy could not be saved.");
    } finally { setBusy(false); }
  }
  async function deactivate(policy: SubmissionPolicy) {
    setBusy(true); setError("");
    try { await deactivateSubmissionPolicy(policy.id); await refresh(); }
    catch { setError("Policy could not be deactivated."); } finally { setBusy(false); }
  }
  async function makeDefault(policyId: number | null) {
    setBusy(true); setError("");
    try { await setCompanyDefaultSubmissionPolicy(policyId); await refresh(); }
    catch { setError("Company default policy could not be changed."); } finally { setBusy(false); }
  }

  return <section className="pm-page">
    <PageHeader title="Submission Policies" description="Configure the evidence employees provide when submitting task work." actions={canCreate && !editing ? <button className="pm-primary" onClick={() => startEdit()}>New policy</button> : undefined} />
    {error && <p className="pm-error" role="alert">{error}</p>}
    <div className="pm-policy-toolbar" role="search" aria-label="Filter submission policies">
      <div className="erp-search">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" />
        </svg>
        <input ref={searchInput} type="search" value={search} maxLength={100} placeholder="Search policies..." aria-label="Search policies"
          onChange={(event) => setSearch(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") setAppliedSearch(search.trim());
            if (event.key === "Escape" && search) { event.preventDefault(); clearSearch(); }
          }} />
        {search && <button type="button" aria-label="Clear search" onClick={clearSearch}>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>}
      </div>
      <label className="erp-switch">
        <input type="checkbox" role="switch" checked={showInactive} onChange={(event) => setShowInactive(event.target.checked)} />
        Include inactive policies
      </label>
    </div>
    <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Submission policies"><table className="pm-table"><thead><tr><th>Policy</th><th>Evidence required</th><th>Review</th><th>Status</th><th>Actions</th></tr></thead><PaginatedRows><tbody>
      {policies.map((policy) => <tr key={policy.id}><td><strong>{policy.name}</strong><small>{policy.description || `Version ${policy.version}`}</small></td><td>{policy.required_evidence_types.map((type) => types.find((item) => item.value === type)?.label || type).join(", ") || "None"}{policy.requirement_groups.map((group, index) => <small key={index}>One of {group.types.join(" or ")}</small>)}</td><td>{policy.review_required ? `Required · ${policy.reviewer_rule.replaceAll("_", " ")}` : "Not required"}</td><td><span className={`pm-status ${policy.is_active ? "" : "pm-status-cancelled"}`}>{policy.is_company_default ? "Company default" : policy.is_active ? "Active" : "Inactive"}</span></td><td className="pm-policy-actions">
        {canUpdate && <button className="pm-link-button" onClick={() => startEdit(policy)}>Edit</button>}
        {canAssign && policy.is_active && !policy.is_company_default && <button className="pm-link-button" onClick={() => void makeDefault(policy.id)}>Set default</button>}
        {canAssign && policy.is_company_default && <button className="pm-link-button" onClick={() => void makeDefault(null)}>Clear default</button>}
        {canDeactivate && policy.is_active && <button className="pm-link-button" disabled={busy} onClick={() => void deactivate(policy)}>Deactivate</button>}
      </td></tr>)}
      {!policies.length && <tr><td colSpan={5}>No submission policies found.</td></tr>}
    </tbody></PaginatedRows></table></div>
    {editorOpen && <form className="pm-panel pm-policy-editor pm-form" onSubmit={(event) => void save(event)}>
      <div className="pm-panel-heading"><h2>{editing !== null ? "Edit policy" : "Create policy"}</h2><button type="button" className="pm-link-button" onClick={() => { setEditing(null); setEditorOpen(false); setForm(blank); }}>Close</button></div>
      <label>Policy name<input required maxLength={160} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
      <label>Description<textarea rows={2} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
      <fieldset><legend>Allowed evidence</legend>{types.map((type) => <label className="pm-check" key={type.value}><input type="checkbox" checked={form.allowed_evidence_types.includes(type.value)} onChange={() => toggle("allowed_evidence_types", type.value)} />{type.label}</label>)}</fieldset>
      <fieldset><legend>Required evidence</legend>{types.filter((type) => form.allowed_evidence_types.includes(type.value)).map((type) => <label className="pm-check" key={type.value}><input type="checkbox" checked={form.required_evidence_types.includes(type.value)} onChange={() => toggle("required_evidence_types", type.value)} />{type.label}</label>)}</fieldset>
      <fieldset><legend>Alternative requirement (at least one)</legend>{types.filter((type) => type.value !== "description" && form.allowed_evidence_types.includes(type.value)).map((type) => <label className="pm-check" key={type.value}><input type="checkbox" checked={form.alternative_types.includes(type.value)} onChange={() => toggle("alternative_types", type.value)} />{type.label}</label>)}</fieldset>
      <div className="pm-form-row"><label>Minimum description length<input type="number" min={0} max={10000} value={form.minimum_description_length} onChange={(event) => setForm({ ...form, minimum_description_length: Number(event.target.value) })} /></label><label>Maximum attachments<input type="number" min={0} max={10} value={form.maximum_attachment_count} onChange={(event) => setForm({ ...form, maximum_attachment_count: Number(event.target.value) })} /></label></div>
      <div className="pm-form-row"><label>Image/document maximum (MiB)<input type="number" min={1} max={25} value={form.maximum_image_size_bytes / 1048576} onChange={(event) => { const value = Number(event.target.value) * 1048576; setForm({ ...form, maximum_image_size_bytes: value, maximum_document_size_bytes: value }); }} /></label><label>Video maximum (MiB)<input type="number" min={1} max={100} value={form.maximum_video_size_bytes / 1048576} onChange={(event) => setForm({ ...form, maximum_video_size_bytes: Number(event.target.value) * 1048576 })} /></label></div>
      <label className="pm-check"><input type="checkbox" checked={form.review_required} onChange={(event) => setForm({ ...form, review_required: event.target.checked })} /> Require reviewer approval</label>
      {form.review_required && <label>Reviewer selection<select value={form.reviewer_rule} onChange={(event) => setForm({ ...form, reviewer_rule: event.target.value as PolicyForm["reviewer_rule"] })}><option value="project_manager">Project manager</option><option value="explicitly_assigned">Explicitly assigned reviewer</option></select></label>}
      {editing === null && <label className="pm-check"><input type="checkbox" checked={form.is_company_default} onChange={(event) => setForm({ ...form, is_company_default: event.target.checked })} /> Set as company default</label>}
      {editing !== null && <label className="pm-check"><input type="checkbox" checked={form.is_active} onChange={(event) => setForm({ ...form, is_active: event.target.checked })} /> Active</label>}
      <div className="pm-dialog-actions"><button type="button" className="pm-secondary" onClick={() => { setEditing(null); setEditorOpen(false); setForm(blank); }}>Cancel</button><button className="pm-primary" disabled={busy}>{busy ? "Saving…" : editing !== null ? "Save policy" : "Create policy"}</button></div>
    </form>}
  </section>;
}
