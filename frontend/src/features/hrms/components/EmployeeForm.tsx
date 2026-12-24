import FormDialog from "../../../shared/components/FormDialog";
import { HrmsFeedback } from "./HrmsUi";
import { useState } from "react";
import type { FormEvent } from "react";
import type { EligibleMembership, HrmsEmployee, ManagementOption } from "../types";

// One form for creating and editing employees, so both show the same fields.

export interface EmployeeFormValues {
  membership_id?: number | null;
  employee_number: string;
  first_name: string;
  last_name: string;
  joining_date: string;
  department_id: number | null;
  designation_id: number | null;
  reporting_manager_id: number | null;
  employment_status: "active" | "inactive" | "terminated";
}

interface EmployeeFormProps {
  mode: "create" | "edit";
  employee?: HrmsEmployee;
  departments: ManagementOption[];
  designations: ManagementOption[];
  managers: ManagementOption[];
  memberships: EligibleMembership[];
  error: string;
  onSubmit: (values: EmployeeFormValues) => Promise<void>;
  onCancel: () => void;
}

// Options are active only. The saved value stays selectable even when it is inactive or not listed,
// so saving the form cannot silently clear it.
function withCurrent(options: ManagementOption[], currentId: number | null, currentName: string | undefined): ManagementOption[] {
  if (currentId === null || options.some((item) => item.id === currentId)) return options;
  return [{ id: currentId, name: currentName ?? "Current value" }, ...options];
}

export default function EmployeeForm({
  mode,
  employee,
  departments,
  designations,
  managers,
  memberships,
  error,
  onSubmit,
  onCancel,
}: EmployeeFormProps) {
  const isEdit = mode === "edit";

  const [membershipId, setMembershipId] = useState<number | null>(employee?.membership_id ?? null);
  const [employeeNumber, setEmployeeNumber] = useState(employee?.employee_number ?? "");
  const [firstName, setFirstName] = useState(employee?.first_name ?? "");
  const [lastName, setLastName] = useState(employee?.last_name ?? "");
  const [joiningDate, setJoiningDate] = useState(employee?.joining_date ?? "");
  const [departmentId, setDepartmentId] = useState<number | null>(employee?.department ?? null);
  const [designationId, setDesignationId] = useState<number | null>(employee?.designation ?? null);
  const [managerId, setManagerId] = useState<number | null>(employee?.reporting_manager ?? null);
  const [status, setStatus] = useState<EmployeeFormValues["employment_status"]>(employee?.employment_status ?? "active");
  const [submitting, setSubmitting] = useState(false);

  // Names come from the linked company user, so they are read-only then.
  const linkedToUser = isEdit ? Boolean(employee?.membership_id) : membershipId !== null;

  const selectMembership = (value: string) => {
    const id = value ? Number(value) : null;
    const item = memberships.find((candidate) => candidate.id === id);
    setMembershipId(id);
    setFirstName(item?.first_name || "");
    setLastName(item?.last_name || "");
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    setSubmitting(true);
    try {
      await onSubmit({
        // Edit does not re-link the membership; the field is omitted.
        ...(isEdit ? {} : { membership_id: membershipId }),
        employee_number: employeeNumber.trim(),
        first_name: firstName,
        last_name: lastName,
        joining_date: joiningDate,
        department_id: departmentId,
        designation_id: designationId,
        reporting_manager_id: managerId,
        employment_status: status,
      });
    } finally {
      setSubmitting(false);
    }
  };

  const departmentChoices = withCurrent(departments, departmentId, employee?.department_name ?? undefined);
  const designationChoices = withCurrent(designations, designationId, employee?.designation_name ?? undefined);
  const managerChoices = withCurrent(managers.filter((item) => item.id !== employee?.id), managerId, employee?.reporting_manager_name ?? undefined);

  return (
    <FormDialog title={isEdit ? "Edit employee details" : "Add employee"} onClose={() => {
      if (!submitting) onCancel();
    }}>
      <form className="hrms-form" onSubmit={handleSubmit} noValidate>
        {error && <HrmsFeedback kind="error">{error}</HrmsFeedback>}

        {isEdit ? (
          <p>
            <strong>Platform access: </strong>
            {employee?.email || "No platform access"}
          </p>
        ) : (
          <label>
            Existing company user
            <select value={membershipId ?? ""} onChange={(event) => selectMembership(event.target.value)}>
              <option value="">No platform access</option>
              {memberships.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.first_name} {item.last_name} — {item.email}
                </option>
              ))}
            </select>
          </label>
        )}

        <label>
          Employee number
          <input value={employeeNumber} onChange={(event) => setEmployeeNumber(event.target.value)} readOnly={isEdit} required />
        </label>

        <div className="hrms-two">
          <label>
            First name
            <input value={firstName} onChange={(event) => setFirstName(event.target.value)} readOnly={linkedToUser} required={!linkedToUser} />
          </label>
          <label>
            Last name
            <input value={lastName} onChange={(event) => setLastName(event.target.value)} readOnly={linkedToUser} />
          </label>
        </div>

        <label>
          Joining date
          <input type="date" value={joiningDate} onChange={(event) => setJoiningDate(event.target.value)} required />
        </label>

        <div className="hrms-two">
          <label>
            Department
            <select value={departmentId ?? ""} onChange={(event) => setDepartmentId(event.target.value ? Number(event.target.value) : null)}>
              <option value="">None</option>
              {departmentChoices.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
          </label>
          <label>
            Designation
            <select value={designationId ?? ""} onChange={(event) => setDesignationId(event.target.value ? Number(event.target.value) : null)}>
              <option value="">None</option>
              {designationChoices.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="hrms-two">
          <label>
            Reporting manager
            <select value={managerId ?? ""} onChange={(event) => setManagerId(event.target.value ? Number(event.target.value) : null)}>
              <option value="">None</option>
              {managerChoices.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
          </label>
          <label>
            Status
            <select value={status} onChange={(event) => setStatus(event.target.value as EmployeeFormValues["employment_status"])}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="terminated">Terminated</option>
            </select>
          </label>
        </div>

        <div className="hrms-actions">
          <button type="button" onClick={onCancel} disabled={submitting}>Cancel</button>
          <button className="hrms-primary" type="submit" disabled={submitting}>
            {submitting ? "Saving..." : isEdit ? "Save changes" : "Create employee"}
          </button>
        </div>
      </form>
    </FormDialog>
  );
}
