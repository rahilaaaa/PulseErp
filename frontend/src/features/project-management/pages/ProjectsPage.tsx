import FormDialog from "../../../shared/components/FormDialog";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import PageHeader from "../../../shared/components/PageHeader";
import { usePermissions } from "../../authorization/usePermissions";
import { createProject, getEligibleProjectMembers, getProjects, getSubmissionPolicies } from "../api";
import type { EligibleProjectMember, Project, ProjectPage, SubmissionPolicy } from "../types";
import "../project-management.css";

interface Props { mineOnly?: boolean }

export default function ProjectsPage({ mineOnly = false }: Props) {
  const { hasPermission } = usePermissions();
  const [page, setPage] = useState<ProjectPage>();
  const [members, setMembers] = useState<EligibleProjectMember[]>([]);
  const [policies, setPolicies] = useState<SubmissionPolicy[]>([]);
  const [appliedSearch, setAppliedSearch] = useState("");
  const [currentPage, setCurrentPage] = useState(1)
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [showForm, setShowForm] = useState(false);
  const canCreate = hasPermission("project_management.projects.create");
  const canAssignPolicy = hasPermission("project_management.policies.assign");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const result = await getProjects({
        page: String(currentPage),
        ...(appliedSearch ? { search: appliedSearch } : {}),
        ...(mineOnly ? { mine: "true" } : {}),
      });      
      setPage(result);
    } catch {
      setError("Projects could not be loaded. Check your access and try again.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let current = true;
    setLoading(true);
    setError("")
    getProjects({ page:String(currentPage),
                ...(appliedSearch ? { search: appliedSearch } : {}), ...(mineOnly ? { mine: "true" } : {}) }).then((result) => {
      if (current) setPage(result);
    }).catch(() => {
      if (current) setError("Projects could not be loaded. Check your access and try again.");
    }).finally(() => {
      if (current) setLoading(false);
    });
    return () => { current = false; };
  }, [mineOnly, appliedSearch, currentPage]);


  

  async function openForm() {
    setError("");
    try {
      const [choices, policyChoices] = await Promise.all([
        getEligibleProjectMembers(), canAssignPolicy ? getSubmissionPolicies({ active: "true" }) : Promise.resolve([]),
      ]);
      setMembers(choices); setPolicies(policyChoices);
      setShowForm(true);
    } catch {
      setError("Active company members could not be loaded.");
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload: Record<string, unknown> = {
      name: String(form.get("name") || "").trim(),
      description: String(form.get("description") || "").trim(),
      project_type: String(form.get("project_type") || "internal"),
      client_reference: String(form.get("client_reference") || "").trim(),
      priority: String(form.get("priority") || "medium"),
      ...(canAssignPolicy ? { default_submission_policy_id: form.get("default_submission_policy_id") ? Number(form.get("default_submission_policy_id")) : null } : {}),
      manager_membership_id: form.get("manager_membership_id") ? Number(form.get("manager_membership_id")) : null,
      start_date: form.get("start_date") || null,
      due_date: form.get("due_date") || null,
    };
    setSaving(true);
    setError("");
    try {
      await createProject(payload);
      setShowForm(false);
      await refresh();
    } catch {
      setError("The project could not be created. Check the project details and your permissions.");
    } finally {
      setSaving(false);
    }
  }

  return <section className="pm-page">
    <PageHeader title={mineOnly ? "My Projects" : "Projects"}
      description={mineOnly ? "Projects where you are the manager or an active member." : "Plan and manage projects for this company."}
      actions={!mineOnly && canCreate ? <button className="pm-primary" onClick={() => void openForm()}>New project</button> : undefined} />
    <form className="pm-toolbar" onSubmit={(event) => { event.preventDefault(); setCurrentPage(1); setAppliedSearch(search); }}>
      <label>Search projects<input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by project name" /></label>
      <button className="pm-secondary" type="submit">Search</button>
    </form>
    {!showForm && error && <p className="pm-error" role="alert">{error}</p>}
    {loading ? <p className="pm-state">Loading projects…</p> : page?.results.length ? <div className="pm-table-wrap" role="region" tabIndex={0} aria-label="Projects">
      <table className="pm-table"><thead><tr><th>Project</th><th>Manager</th><th>Status</th><th>Due date</th><th>Members</th></tr></thead>
        <tbody>{page.results.map((project: Project) => <tr key={project.id}>
          <td><Link to={`/projects/list/${project.id}`}><strong>{project.name}</strong><small>{project.code} · {project.project_type === "client" ? project.client_reference : "Internal"}</small></Link></td>
          <td>{project.manager_name || "Unassigned"}</td><td><span className={`pm-status pm-status-${project.status}`}>{project.status.replaceAll("_", " ")}</span></td>
          <td>{project.due_date || "—"}</td><td>{project.member_count}</td>
        </tr>)}</tbody>
      </table>

      {/* {page.count > 7 && (
        <div>
          <button disabled={currentPage===1} onClick={() => setCurrentPage(currentPage - 1)}>
            P
          </button>
          <span>Page {currentPage} of {Math.ceil(page.count /7)}</span>

          <button disabled={currentPage * 7 >= page.count} onClick={() => setCurrentPage(currentPage+1)}>
              n
          </button>
        </div>
      )} */}
    </div> : <div className="pm-empty"><h2>No projects yet</h2><p>Projects you can access will appear here.</p></div>}
    {showForm && <FormDialog title="Create project" className="pm-dialog" busy={saving} onClose={() => setShowForm(false)}>
      {error && <p className="pm-error" role="alert">{error}</p>}
      <form onSubmit={(event) => void submit(event)}>
        <label>Project name<input name="name" required maxLength={200} /></label>
        <label>Project type<select name="project_type"><option value="internal">Internal</option><option value="client">Client</option></select></label>
        <label>Client name or reference<input name="client_reference" maxLength={200} placeholder="Required for client projects" /></label>
        <label>Project manager<select name="manager_membership_id" defaultValue=""><option value="">Unassigned</option>{members.map((member) => <option value={member.id} key={member.id}>{member.name} · {member.email}</option>)}</select></label>
        {canAssignPolicy && <label>Default submission policy<select name="default_submission_policy_id" defaultValue=""><option value="">Use company or system default</option>{policies.map((policy) => <option key={policy.id} value={policy.id}>{policy.name}{policy.is_company_default ? " · Company default" : ""}</option>)}</select></label>}
        <label>Priority<select name="priority" defaultValue="medium"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <div className="pm-form-row"><label>Start date<input name="start_date" type="date" /></label><label>Due date<input name="due_date" type="date" /></label></div>
        <label>Description<textarea name="description" rows={3} /></label>
        <div className="pm-dialog-actions"><button type="button" className="pm-secondary" onClick={() => setShowForm(false)}>Cancel</button><button className="pm-primary" disabled={saving}>{saving ? "Creating…" : "Create project"}</button></div>
      </form>
    </FormDialog>}
  </section>;
}
