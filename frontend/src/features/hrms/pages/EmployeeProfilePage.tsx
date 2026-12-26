import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { getEmployee, getManagementOptions, updateEmployee } from "../api";
import type { HrmsEmployee, ManagementOptions } from "../types";
import EmployeeForm, { type EmployeeFormValues } from "../components/EmployeeForm";
import { HrmsFeedback, HrmsHeader, StatusBadge } from "../components/HrmsUi";
import { usePermissions } from "../../authorization/usePermissions";

const parents = [{ label: "Employees & Organization", to: "/hrms/employees" }];

export default function EmployeeProfilePage() {
  const { id } = useParams();
  return <EmployeeProfile key={id} id={id} />;
}

function EmployeeProfile({ id }: { id?: string }) {
  const { hasPermission } = usePermissions();
  const canManage = hasPermission("hrms.employee.manage");
  const [searchParams] = useSearchParams();
  const [employee, setEmployee] = useState<HrmsEmployee | null>(null);
  const [choices, setChoices] = useState<ManagementOptions>({ departments: [], designations: [], reporting_managers: [] });
  // The Employees list links here with ?edit=1 to open the editor directly.
  const [editing, setEditing] = useState(canManage && searchParams.get("edit") === "1");
  const [formError, setFormError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [saved, setSaved] = useState(false);

  const [editSource, setEditSource] = useState({ searchParams, canManage });
  if (editSource.searchParams !== searchParams || editSource.canManage !== canManage) {
    setEditSource({ searchParams, canManage });
    setEditing(canManage && searchParams.get("edit") === "1");
  }

  // Detail only by default. Form choices come from the management options when the editor opens.
  useEffect(() => {
    if (!id) return;
    let active = true;
    void getEmployee(Number(id))
      .then((current) => { if (active) setEmployee(current); })
      .catch((caught: unknown) => {
        if (!active) return;
        const status = (caught as { response?: { status?: number } }).response?.status;
        setLoadError(status === 404 ? "This employee is not available to you." : "Unable to load this employee.");
      });
    return () => { active = false; };
  }, [id]);

  useEffect(() => {
    if (!editing || !canManage) return;
    let active = true;
    void getManagementOptions()
      .then((options) => { if (active) setChoices(options); })
      .catch(() => { if (active) setChoices({ departments: [], designations: [], reporting_managers: [] }); });
    return () => { active = false; };
  }, [editing, canManage]);

  if (!employee) return (
    <section className="hrms-page">
      <HrmsHeader title="Employee profile" parents={parents} />
      {loadError ? <HrmsFeedback kind="error">{loadError}</HrmsFeedback>
        : <HrmsFeedback kind="loading">Loading employee profile…</HrmsFeedback>}
    </section>
  );

  const save = async (values: EmployeeFormValues) => {
    setFormError("");
    try {
      await updateEmployee(employee.id, { ...values });
    } catch (caught) {
      const data = (caught as { response?: { data?: unknown } }).response?.data;
      if (data && typeof data === "object") {
        const detail = Object.entries(data as Record<string, unknown>)
          .map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`)
          .join(" ");
        setFormError(detail || "Unable to update employee.");
      } else {
        setFormError("Unable to update employee.");
      }
      return;
    }

    // The save succeeded. Refetch the authorized detail instead of trusting the mutation response,
    // which may be a minimal acknowledgment for callers without read scope.
    setEditing(false);
    setSaved(true);
    try {
      setEmployee(await getEmployee(employee.id));
    } catch (caught) {
      const status = (caught as { response?: { status?: number } }).response?.status;
      setEmployee(null);
      setLoadError(status === 403 || status === 404
        ? "This employee is no longer available to you."
        : "Employee details were saved, but they could not be refreshed. Reload to see the latest details.");
    }
  };

  return (
    <section className="hrms-page">
      <HrmsHeader title={`${employee.first_name} ${employee.last_name}`.trim()} parents={parents} actions={canManage ?
        <button className="hrms-primary" onClick={() => { setFormError(""); setSaved(false); setEditing(true); }}>Edit details</button> : undefined} />
      {saved && <HrmsFeedback kind="success">Employee details saved.</HrmsFeedback>}

      <div className="hrms-card hrms-profile">
        <p><strong>Employee ID</strong>{employee.employee_number}</p>
        <p><strong>Email</strong>{employee.email || "No platform access"}</p>
        <p><strong>Department</strong>{employee.department_name || "—"}</p>
        <p><strong>Designation</strong>{employee.designation_name || "—"}</p>
        <p><strong>Joining date</strong>{employee.joining_date}</p>
        <p><strong>Reporting manager</strong>{employee.reporting_manager_name || "—"}</p>
        <p><strong>Status</strong><span><StatusBadge status={employee.employment_status} /></span></p>
      </div>

      {editing && canManage && (
        <EmployeeForm
          mode="edit"
          employee={employee}
          departments={choices.departments}
          designations={choices.designations}
          managers={choices.reporting_managers}
          memberships={[]}
          error={formError}
          onSubmit={save}
          onCancel={() => setEditing(false)}
        />
      )}
    </section>
  );
}
