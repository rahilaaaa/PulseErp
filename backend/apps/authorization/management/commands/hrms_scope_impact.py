"""Read-only comparison of legacy and combined HRMS scopes.

Run only against an explicitly approved database. The command never syncs
permissions or creates business records.
"""

import json

from django.core.management.base import BaseCommand

from apps.authorization.access import get_company_permissions
from apps.company_modules.services.availability import module_available_for_company
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole
from pulse_plugin_hrms.models import AttendanceRecord, Employee, LeaveBalance, LeaveRequest
from pulse_plugin_hrms.services.scope import authorized_employees, read_employees


class Command(BaseCommand):
    help = "Aggregate read-only HRMS scope impact; requires separate approval for persistent data."

    def handle(self, *args, **options):
        totals = {key: 0 for key in (
            "companies_scanned", "memberships_scanned", "legacy_holders",
            "new_scoped_holders", "cross_role_widening", "manage_dependent_widening",
            "missing_mapping", "inactive_mapping", "direct_reports", "module_unavailable",
            "unauthorized_expansion", "unexpected_loss", "unresolved",
            "proposed_record_expansion", "proposed_record_loss",
            "owner_bypass",
        )}
        for company in Company.objects.iterator():
            totals["companies_scanned"] += 1
            available = module_available_for_company(company, "hrms")
            memberships = CompanyMembership.objects.filter(company=company,
                status=CompanyMembership.Status.ACTIVE).select_related("user")
            for membership in memberships.iterator():
                totals["memberships_scanned"] += 1
                if not available:
                    totals["module_unavailable"] += 1
                permissions = get_company_permissions(user=membership.user, company=company)
                if membership.role == CompanyMembership.Role.OWNER:
                    totals["owner_bypass"] += 1
                if any(f"hrms.{resource}.view" in permissions
                        for resource in ("employee", "attendance", "leave")):
                    totals["legacy_holders"] += 1
                if any(f"hrms.{resource}.view_{scope}" in permissions
                        for resource in ("employee", "attendance", "leave")
                        for scope in ("own", "team", "all")):
                    totals["new_scoped_holders"] += 1
                actor_employee = Employee.objects.filter(company=company, membership=membership).first()
                if actor_employee is None:
                    totals["missing_mapping"] += 1
                elif actor_employee.employment_status != Employee.EmploymentStatus.ACTIVE:
                    totals["inactive_mapping"] += 1
                if actor_employee is not None:
                    totals["direct_reports"] += Employee.objects.filter(company=company,
                        reporting_manager=actor_employee).count()
                role_grants = [set(role.role.role_permissions.filter(permission__is_active=True)
                    .values_list("permission__codename", flat=True))
                    for role in MembershipRole.objects.filter(membership=membership)
                        .select_related("role")]
                if membership.role != CompanyMembership.Role.OWNER and any(
                    f"hrms.{resource}.view" in permissions
                    and ("hrms.attendance.manage" if resource == "attendance" else "hrms.employee.manage") in permissions
                    and not any({f"hrms.{resource}.view",
                        "hrms.attendance.manage" if resource == "attendance" else "hrms.employee.manage"} <= grant
                        for grant in role_grants)
                    for resource in ("employee", "attendance", "leave")
                ):
                    totals["cross_role_widening"] += 1
                for resource in ("employee", "attendance", "leave"):
                    legacy = f"hrms.{resource}.view"
                    new = {f"hrms.{resource}.view_{scope}" for scope in ("own", "team", "all")}
                    broad = "hrms.attendance.manage" if resource == "attendance" else "hrms.employee.manage"
                    if legacy in permissions and broad in permissions:
                        totals["manage_dependent_widening"] += 1
                    if not available or company.status != Company.Status.ACTIVE:
                        continue
                    # old: the pre-change evaluator (oracle).
                    # adapter: current evaluator with new grants removed; must equal old.
                    # proposed: current evaluator with the actor's full effective grants.
                    old_ids = (set(authorized_employees(company=company, membership=membership,
                        permissions=permissions, attendance=resource == "attendance").values_list("pk", flat=True))
                        if legacy in permissions else set())
                    adapter_ids = set(read_employees(company=company, membership=membership,
                        permissions=permissions - new, resource=resource).values_list("pk", flat=True))
                    proposed_ids = set(read_employees(company=company, membership=membership,
                        permissions=permissions, resource=resource).values_list("pk", flat=True))
                    totals["unexpected_loss"] += len(old_ids - proposed_ids)
                    totals["unauthorized_expansion"] += len(adapter_ids - old_ids)
                    models = {"employee": (Employee,), "attendance": (AttendanceRecord,),
                        "leave": (LeaveBalance, LeaveRequest)}[resource]
                    for model in models:
                        employee_filter = "pk__in" if model is Employee else "employee_id__in"

                        def record_ids(employee_set):
                            return set(model.objects.filter(company=company, **{employee_filter: employee_set})
                                .values_list("pk", flat=True))

                        old_records = record_ids(old_ids)
                        adapter_records = record_ids(adapter_ids)
                        proposed_records = record_ids(proposed_ids)
                        totals["proposed_record_loss"] += len(old_records - proposed_records)
                        totals["unauthorized_expansion"] += len(adapter_records - old_records)
                        totals["proposed_record_expansion"] += len(proposed_records - old_records)
                        if adapter_records != old_records or adapter_ids != old_ids:
                            totals["unresolved"] += 1
        self.stdout.write(json.dumps(totals, sort_keys=True))
