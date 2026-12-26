import PaginatedRows from "../../../shared/components/PaginatedRows";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { createDepartment, createDesignation, createEmployee, getDepartments, getDesignations, getEligibleMemberships, getEmployees, getManagementOptions } from "../api";
import type { EligibleMembership, HrmsEmployee, HrmsLookup, ManagementOptions } from "../types";
import EmployeeForm, { type EmployeeFormValues } from "../components/EmployeeForm";
import { HrmsFeedback, HrmsHeader, HrmsTable, StatusBadge } from "../components/HrmsUi";
import { usePermissions } from "../../authorization/usePermissions";

const EMPTY_CHOICES: ManagementOptions = { departments: [], designations: [], reporting_managers: [] };

export default function EmployeesPage() {
  const { hasPermission, hasAnyPermission } = usePermissions();
  // The directory needs employee read. Without it the page still supports adding employees from the options list.
  const canReadDirectory = hasAnyPermission(["hrms.employee.view_team", "hrms.employee.view_all", "hrms.employee.view"]);
  const canManageEmployees = hasPermission("hrms.employee.manage");
  const canViewDepartments = hasPermission("hrms.department.view");
  const canViewDesignations = hasPermission("hrms.designation.view");
  const canViewLookups = canViewDepartments || canViewDesignations;
  const canManageDepartments = hasPermission("hrms.department.manage");
  const canManageDesignations = hasPermission("hrms.designation.manage");
  const [employees, setEmployees] = useState<HrmsEmployee[]>([]);
  const [departments, setDepartments] = useState<HrmsLookup[]>([]);
  const [designations, setDesignations] = useState<HrmsLookup[]>([]);
  const [memberships, setMemberships] = useState<EligibleMembership[]>([]);
  const [choices, setChoices] = useState<ManagementOptions>(EMPTY_CHOICES);
  const [open, setOpen] = useState(false);
  const [formError, setFormError] = useState("");
  const [departmentName, setDepartmentName] = useState("");
  const [designationName, setDesignationName] = useState("");
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [search, setSearch] = useState("");
  const query = search.trim().toLowerCase();
  const visible = employees.filter((item) => [item.employee_number, item.first_name + " " + item.last_name, item.department_name, item.designation_name]
    .some((value) => value?.toLowerCase().includes(query)));

  // Each lookup is requested only when its own grant is held; eligible memberships need employee management.
  const load = useCallback((isCurrent: () => boolean = () => true) =>
    Promise.all([
      canReadDirectory ? getEmployees() : Promise.resolve([] as HrmsEmployee[]),
      canViewDepartments ? getDepartments() : Promise.resolve([] as HrmsLookup[]),
      canViewDesignations ? getDesignations() : Promise.resolve([] as HrmsLookup[]),
      canManageEmployees ? getEligibleMemberships() : Promise.resolve([] as EligibleMembership[]),
      canManageEmployees ? getManagementOptions() : Promise.resolve(EMPTY_CHOICES),
    ]).then(([people, deps, roles, eligible, options]) => {
      if (!isCurrent()) return;
      setError("");
      setEmployees(people); setDepartments(deps); setDesignations(roles); setMemberships(eligible); setChoices(options);
      setLoaded(true);
    }), [canReadDirectory, canViewDepartments, canViewDesignations, canManageEmployees]);
  useEffect(() => {
    let active = true;
    void load(() => active).catch(() => { if (active) setError("Unable to load employees."); });
    return () => { active = false; };
  }, [load]);
  const addDepartment = async () => { if (!departmentName.trim()) return; try { await createDepartment(departmentName.trim()); setDepartmentName(""); await load(); } catch { setError("Unable to save department."); } };
  const addDesignation = async () => { if (!designationName.trim()) return; try { await createDesignation(designationName.trim()); setDesignationName(""); await load(); } catch { setError("Unable to save designation."); } };

  const submit = async (values: EmployeeFormValues) => {
    setFormError("");

    if (values.membership_id && employees.some((employee) => employee.membership_id === values.membership_id)) {
      setFormError("This company user is already linked to an employee.");
      return;
    }

    if (employees.some((employee) => employee.employee_number === values.employee_number)) {
      setFormError("An employee with this number already exists.");
      return;
    }

    try {
      await createEmployee({ ...values });
    } catch (caught) {
      const responseData = (caught as { response?: { data?: unknown } }).response?.data;
      if (responseData && typeof responseData === "object") {
        const detail = Object.entries(responseData as Record<string, unknown>).map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" ");
        setFormError(detail || "Unable to save employee. Check the entered details.");
      } else setFormError("Unable to save employee. Check the entered details.");
      return;
    }

    // The employee is saved; errors below are UI-only.
    setOpen(false);
    try { await load(); } catch { setError("Employee was saved, but the employee list could not be refreshed."); }
  };

  return <section className="hrms-page">
    <HrmsHeader title="Employees & Organization" actions={canManageEmployees ? <button className="hrms-primary" onClick={() => { setFormError(""); setOpen(true); }}>Add employee</button> : undefined} />
    {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}
    {canReadDirectory ? <HrmsTable title="Employee directory" loading={!loaded && !error} error={error}
      empty={!visible.length && (query ? "No employees match your search." : "No employees yet.")}
      controls={<label>Search employees<input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Name, ID, or department" /></label>}><thead><tr><th>Employee ID</th><th>Name</th><th>Department</th><th>Designation</th><th>Joining date</th><th>Status</th><th>Actions</th></tr></thead><PaginatedRows><tbody>{visible.map((employee) => <tr key={employee.id}><td>{employee.employee_number}</td><td>{employee.first_name} {employee.last_name}</td><td>{employee.department_name || "—"}</td><td>{employee.designation_name || "—"}</td><td>{employee.joining_date}</td><td><StatusBadge status={employee.employment_status} /></td><td><div className="hrms-actions"><Link to={`/hrms/employees/${employee.id}`}>View</Link>{canManageEmployees && <Link to={`/hrms/employees/${employee.id}?edit=1`}>Edit</Link>}</div></td></tr>)}</tbody></PaginatedRows></HrmsTable> : <section className="hrms-card"><p>The employee directory needs employee read access. You can still add employees.</p></section>}
    {canViewLookups && <div className="hrms-widgets">
      {hasPermission("hrms.department.view") && <section className="hrms-card">
        <h2>Departments</h2>
        {canManageDepartments && <form className="hrms-toolbar" onSubmit={(event) => { event.preventDefault(); void addDepartment(); }}>
          <label>Department name<input value={departmentName} required onChange={(event) => setDepartmentName(event.target.value)} /></label>
          <button className="hrms-primary">Add department</button>
        </form>}
        <ul className="hrms-list">{departments.filter((item) => item.is_active).map((item) => <li key={item.id}>{item.name}</li>)}</ul>
        {loaded && !departments.some((item) => item.is_active) && <HrmsFeedback>No active departments.</HrmsFeedback>}
      </section>}
      {hasPermission("hrms.designation.view") && <section className="hrms-card">
        <h2>Designations</h2>
        {canManageDesignations && <form className="hrms-toolbar" onSubmit={(event) => { event.preventDefault(); void addDesignation(); }}>
          <label>Designation name<input value={designationName} required onChange={(event) => setDesignationName(event.target.value)} /></label>
          <button className="hrms-primary">Add designation</button>
        </form>}
        <ul className="hrms-list">{designations.filter((item) => item.is_active).map((item) => <li key={item.id}>{item.name}</li>)}</ul>
        {loaded && !designations.some((item) => item.is_active) && <HrmsFeedback>No active designations.</HrmsFeedback>}
      </section>}
    </div>}
    {open && canManageEmployees && <EmployeeForm mode="create" departments={choices.departments} designations={choices.designations} managers={choices.reporting_managers} memberships={memberships} error={formError} onSubmit={submit} onCancel={() => setOpen(false)} />}
  </section>;
}
