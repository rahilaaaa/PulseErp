from django.core.exceptions import ValidationError
from django.db import transaction

from apps.memberships.models import CompanyMembership

from .. import notifications
from ..models import Employee
from .scope import actor_employee_scope


def _require_manage(*, company, actor, employee=None):
    if actor is None:
        raise ValidationError({"permission": "Employee management requires an actor."})
    targets = actor_employee_scope(company=company, actor=actor, permission="hrms.employee.manage")
    if employee is None:
        # A manager without an employee record can still create employees.
        from apps.authorization.access import has_company_permission
        from apps.company_modules.services.availability import module_available_for_company
        from apps.memberships.models import CompanyMembership
        if not (company.status == "active" and module_available_for_company(company, "hrms")
                and CompanyMembership.objects.filter(company=company, user=actor,
                    status=CompanyMembership.Status.ACTIVE).exists()
                and has_company_permission(user=actor, company=company, permission="hrms.employee.manage")):
            raise ValidationError({"permission": "Employee management is not authorized."})
    elif not targets.filter(pk=employee.pk).exists():
        raise ValidationError({"permission": "Employee management is not authorized."})


def _same_company(obj, company, label):
    if obj is not None and obj.company_id != company.id:
        raise ValidationError({label: f"{label.title()} belongs to another company."})


def validate_employee_relationships(*, company, membership=None, department=None,
                                    designation=None, reporting_manager=None,
                                    employee=None):
    _same_company(department, company, "department")
    _same_company(designation, company, "designation")
    _same_company(reporting_manager, company, "reporting manager")
    if reporting_manager is not None and employee is not None and reporting_manager.pk == employee.pk:
        raise ValidationError({"reporting_manager": "An employee cannot manage themselves."})
    if membership is not None:
        if membership.company_id != company.id:
            raise ValidationError({"membership": "Membership belongs to another company."})
        if membership.status != CompanyMembership.Status.ACTIVE:
            raise ValidationError({"membership": "Membership must be active."})
        linked = Employee.objects.filter(company=company, membership=membership)
        if employee is not None:
            linked = linked.exclude(pk=employee.pk)
        if linked.exists():
            raise ValidationError({"membership": "This membership is already linked to an employee."})


@transaction.atomic
@transaction.atomic
def create_employee(*, company, validated_data, actor=None):
    _require_manage(company=company, actor=actor)
    membership = validated_data.get("membership")
    department = validated_data.get("department")
    designation = validated_data.get("designation")
    manager = validated_data.get("reporting_manager")
    validate_employee_relationships(
        company=company, membership=membership, department=department,
        designation=designation, reporting_manager=manager,
    )
    if membership is not None:
        validated_data["first_name"] = membership.user.first_name
        validated_data["last_name"] = membership.user.last_name
    employee = Employee.objects.create(company=company, **validated_data)
    if employee.reporting_manager_id:
        notifications.manager_assigned(employee, actor=actor)
    return employee


@transaction.atomic
def update_employee(*, employee, validated_data, actor=None):
    employee = Employee.objects.select_for_update().get(pk=employee.pk, company=employee.company)
    _require_manage(company=employee.company, actor=actor, employee=employee)
    membership = validated_data.get("membership", employee.membership)
    validate_employee_relationships(
        company=employee.company, membership=membership,
        department=validated_data.get("department", employee.department),
        designation=validated_data.get("designation", employee.designation),
        reporting_manager=validated_data.get("reporting_manager", employee.reporting_manager),
        employee=employee,
    )
    if membership is not None:
        validated_data["first_name"] = membership.user.first_name
        validated_data["last_name"] = membership.user.last_name
    previous_manager_id = employee.reporting_manager_id
    for key, value in validated_data.items():
        setattr(employee, key, value)
    employee.save()
    if employee.reporting_manager_id and employee.reporting_manager_id != previous_manager_id:
        notifications.manager_assigned(employee, actor=actor)
    return employee


@transaction.atomic
def link_employee_membership(*, employee, membership, actor=None):
    employee = Employee.objects.select_for_update().get(pk=employee.pk, company=employee.company)
    _require_manage(company=employee.company, actor=actor, employee=employee)
    membership = CompanyMembership.objects.select_for_update().select_related("user").get(
        pk=membership.pk, company=employee.company)
    validate_employee_relationships(company=employee.company, membership=membership, employee=employee)
    employee.membership = membership
    employee.first_name = membership.user.first_name
    employee.last_name = membership.user.last_name
    employee.save(update_fields=["membership", "first_name", "last_name", "updated_at"])
    return employee
