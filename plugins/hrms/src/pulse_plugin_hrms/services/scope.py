from django.db.models import Q

from apps.authorization.access import get_company_permissions
from apps.company_modules.services.availability import module_available_for_company
from apps.memberships.models import CompanyMembership

from ..models import Employee


def authorized_employees(*, company, membership, permissions, attendance=False, include_self=True):
    """Existing permission-based scope: company managers, otherwise self/reports.

    Leave settings/decision permissions never widen the employee set.
    """
    qs = Employee.objects.filter(company=company)
    if membership.company_id != company.pk or membership.status != CompanyMembership.Status.ACTIVE:
        return qs.none()
    broad_permission = "hrms.attendance.manage" if attendance else "hrms.employee.manage"
    if broad_permission in permissions:
        return qs
    manager = Employee.objects.filter(company=company, membership=membership).values("pk")
    scope = Q(reporting_manager_id__in=manager)
    if include_self:
        scope |= Q(membership=membership)
    return qs.filter(scope)


READ_RESOURCES = ("employee", "attendance", "leave")


def read_permissions(resource):
    if resource not in READ_RESOURCES:
        raise ValueError("Unknown HRMS read resource")
    return tuple(f"hrms.{resource}.view_{scope}" for scope in ("own", "team", "all")) + (f"hrms.{resource}.view",)


def can_read(*, resource, permissions, personal=False):
    own, team, all_company, legacy = read_permissions(resource)
    return bool(({own, legacy} if personal else {own, team, all_company, legacy}) & set(permissions))


def read_employees(*, company, membership, permissions, resource, personal=False):
    """Union new scopes with the old resource-specific evaluator at request time."""
    own, team, all_company, legacy = read_permissions(resource)
    qs = Employee.objects.filter(company=company)
    if membership is None or membership.company_id != company.pk or membership.status != CompanyMembership.Status.ACTIVE or company.status != "active":
        return qs.none()
    if personal:
        # A broad grant never opens a /me endpoint.
        if legacy in permissions:
            return qs.filter(membership=membership)
        if own in permissions:
            return qs.filter(membership=membership, employment_status=Employee.EmploymentStatus.ACTIVE)
        return qs.none()
    if all_company in permissions:
        return qs
    scope = Q(pk__in=[])
    actor = qs.filter(membership=membership, employment_status=Employee.EmploymentStatus.ACTIVE).values("pk")
    if own in permissions:
        scope |= Q(pk__in=actor)
    if team in permissions:
        scope |= Q(reporting_manager_id__in=actor)
    if legacy in permissions:
        legacy_qs = authorized_employees(company=company, membership=membership,
            permissions=permissions, attendance=resource == "attendance")
        scope |= Q(pk__in=legacy_qs)
    return qs.filter(scope).distinct()


def decision_employees(*, company, actor):
    """Leave decisions retain the historical employee.manage widening."""
    employees = actor_employee_scope(company=company, actor=actor, permission="hrms.leave.decide")
    membership = CompanyMembership.objects.filter(company=company, user=actor,
        status=CompanyMembership.Status.ACTIVE).first()
    if membership is None or not module_available_for_company(company, "hrms"):
        return employees.none()
    return employees.exclude(membership=membership)


def actor_employee_scope(*, company, actor, permission):
    """Enforce mutation permission and scope even for direct service callers."""
    membership = CompanyMembership.objects.filter(company=company, user=actor, status=CompanyMembership.Status.ACTIVE).first()
    permissions = get_company_permissions(user=actor, company=company)
    if membership is None or permission not in permissions or company.status != "active" or not module_available_for_company(company, "hrms"):
        return Employee.objects.none()
    if permission in {"hrms.employee.manage", "hrms.attendance.manage"}:
        return Employee.objects.filter(company=company)
    return authorized_employees(company=company, membership=membership, permissions=permissions)
