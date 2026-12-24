from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.memberships.models import CompanyMembership

from .. import notifications
from ..models import CompanyHoliday, Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveRequestHistory, LeaveType
from .attendance import attendance_date_for
from .scope import actor_employee_scope


def get_leave_policy(company):
    policy, _created = LeavePolicy.objects.get_or_create(company=company)
    return policy


def leave_year_for(*, company, target_date):
    policy = get_leave_policy(company)
    start = date(target_date.year, policy.leave_year_start_month, policy.leave_year_start_day)
    return target_date.year if target_date >= start else target_date.year - 1


def calculate_leave_duration(*, company, start_date, end_date, is_half_day=False, half_day_period=""):
    if end_date < start_date:
        raise ValidationError({"end_date": "End date must not be earlier than start date."})
    policy = get_leave_policy(company)
    if is_half_day:
        if not policy.allow_half_day:
            raise ValidationError({"is_half_day": "Half-day leave is disabled by company policy."})
        if start_date != end_date:
            raise ValidationError({"is_half_day": "Half-day leave must cover one date."})
        if half_day_period not in {LeaveRequest.HalfDayPeriod.MORNING, LeaveRequest.HalfDayPeriod.AFTERNOON}:
            raise ValidationError({"half_day_period": "Select morning or afternoon."})
    holidays = set()
    if policy.exclude_holidays:
        holidays = set(CompanyHoliday.objects.filter(company=company, date__range=(start_date, end_date)).values_list("date", flat=True))
    total = Decimal("0")
    current = start_date
    while current <= end_date:
        excluded_weekend = policy.exclude_weekends and current.weekday() >= 5
        excluded_holiday = current in holidays
        if not excluded_weekend and not excluded_holiday:
            total += Decimal("0.5") if is_half_day else Decimal("1")
        current += timedelta(days=1)
    if total <= 0:
        raise ValidationError({"duration": "The selected dates contain no working leave days."})
    return total


def _balance_allowed(*, policy, leave_type):
    return policy.allow_negative_balance or leave_type.allow_negative_balance


@transaction.atomic
def sync_leave_balance(*, company, employee, leave_type, leave_year):
    balance, _created = LeaveBalance.objects.select_for_update().get_or_create(
        company=company,
        employee=employee,
        leave_type=leave_type,
        leave_year=leave_year,
        defaults={"allocated_days": leave_type.annual_allocation},
    )
    # A balance is created when the employee first opens the leave page. Keep
    # untouched balances aligned with the allocation configured by HR. Once
    # leave has activity, retain the historical allocation for that year.
    if (
        balance.used_days == Decimal("0")
        and balance.pending_days == Decimal("0")
        and balance.allocated_days != leave_type.annual_allocation
    ):
        balance.allocated_days = leave_type.annual_allocation
        balance.save(update_fields=["allocated_days", "updated_at"])
    requests = LeaveRequest.objects.filter(
        company=company, employee=employee, leave_type=leave_type,
        start_date__year__gte=leave_year - 1,
    )
    approved = Decimal("0")
    pending = Decimal("0")
    for request in requests:
        if leave_year_for(company=company, target_date=request.start_date) != leave_year:
            continue
        if request.status == LeaveRequest.Status.APPROVED:
            approved += request.duration
        elif request.status == LeaveRequest.Status.PENDING:
            pending += request.duration
    balance.used_days = approved
    balance.pending_days = pending
    balance.save(update_fields=["used_days", "pending_days", "updated_at"])
    return balance


def _record_leave_history(*, request, actor, new_status, comment="", previous_status=None):
    return LeaveRequestHistory.objects.create(
        company=request.company,
        leave_request=request,
        previous_status=request.status if previous_status is None else previous_status,
        new_status=new_status,
        actor=actor,
        comment=comment,
    )


@transaction.atomic
def submit_leave_request(*, company, employee, leave_type, start_date, end_date,
                         is_half_day, half_day_period, reason, reporting_manager=None, actor=None):
    from apps.authorization.access import has_company_permission
    from apps.company_modules.services.availability import module_available_for_company
    if (actor is None or company.status != "active" or not module_available_for_company(company, "hrms")
            or not CompanyMembership.objects.filter(company=company, user=actor,
                status=CompanyMembership.Status.ACTIVE, employee_records=employee).exists()
            or not has_company_permission(user=actor, company=company, permission="hrms.leave.request")):
        raise ValidationError({"permission": "Leave request is not authorized."})
    employee = Employee.objects.select_for_update().get(pk=employee.pk, company=company)
    leave_type = LeaveType.objects.select_for_update().get(pk=leave_type.pk, company=company)
    if employee.employment_status != Employee.EmploymentStatus.ACTIVE:
        raise ValidationError({"employee": "Only active employees can request leave."})
    if not leave_type.is_active:
        raise ValidationError({"leave_type": "This leave type is inactive."})
    policy = get_leave_policy(company)
    today = attendance_date_for(company, timezone.now())
    if not policy.allow_past_requests and start_date < today:
        raise ValidationError({"start_date": "Past leave dates are not allowed."})
    leave_year = leave_year_for(company=company, target_date=start_date)
    if leave_year_for(company=company, target_date=end_date) != leave_year:
        raise ValidationError({"end_date": "A request cannot cross leave years."})
    duration = calculate_leave_duration(
        company=company, start_date=start_date, end_date=end_date,
        is_half_day=is_half_day, half_day_period=half_day_period,
    )
    overlap = LeaveRequest.objects.filter(
        company=company, employee=employee,
        status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
        start_date__lte=end_date, end_date__gte=start_date,
    ).exists()
    if overlap:
        raise ValidationError({"dates": "The selected dates overlap an existing leave request."})
    balance = sync_leave_balance(company=company, employee=employee, leave_type=leave_type, leave_year=leave_year)
    if not _balance_allowed(policy=policy, leave_type=leave_type) and balance.available_days < duration:
        raise ValidationError({"balance": "There is not enough available leave balance."})
    auto_approved = not (policy.approval_required and leave_type.requires_approval)

    # The manager chosen on the form; falls back to the profile manager.
    manager = reporting_manager if reporting_manager is not None else employee.reporting_manager
    if manager is not None:
        _validate_reporting_manager(company=company, employee=employee, manager=manager)
    if manager is None and not auto_approved:
        raise ValidationError({"reporting_manager": "Choose a reporting manager for this leave request."})

    status = LeaveRequest.Status.APPROVED if auto_approved else LeaveRequest.Status.PENDING
    request = LeaveRequest.objects.create(
        company=company, employee=employee, leave_type=leave_type,
        start_date=start_date, end_date=end_date, duration=duration,
        is_half_day=is_half_day, half_day_period=half_day_period or "",
        reason=reason, status=status, reporting_manager=manager,
        decided_at=timezone.now() if auto_approved else None,
    )
    _record_leave_history(request=request, actor=None, new_status=status)
    sync_leave_balance(company=company, employee=employee, leave_type=leave_type, leave_year=leave_year)

    # In-app rows commit with the request; pushes and emails follow the commit.
    if auto_approved:
        notifications.leave_decided(request)
    else:
        notifications.leave_submitted(request)
    return request


def _validate_reporting_manager(*, company, employee, manager):
    if manager.company_id != company.pk:
        raise ValidationError({"reporting_manager": "Reporting manager does not belong to this company."})
    if manager.pk == employee.pk:
        raise ValidationError({"reporting_manager": "You cannot be your own reporting manager."})
    if manager.employment_status != Employee.EmploymentStatus.ACTIVE:
        raise ValidationError({"reporting_manager": "Reporting manager must be an active employee."})
    if manager.membership_id is None:
        raise ValidationError({"reporting_manager": "The reporting manager needs platform access to receive leave emails."})
    if manager.membership.status != CompanyMembership.Status.ACTIVE:
        raise ValidationError({"reporting_manager": "The reporting manager needs an active membership."})


@transaction.atomic
def decide_leave_request(*, request_id, company, actor, approve, comment=""):
    employees = actor_employee_scope(company=company, actor=actor, permission="hrms.leave.decide")
    request = LeaveRequest.objects.select_for_update().select_related("employee", "leave_type").get(pk=request_id, company=company, employee__in=employees)
    if request.status != LeaveRequest.Status.PENDING:
        raise ValidationError({"status": "Only pending leave requests can be decided."})
    actor_membership_id = CompanyMembership.objects.filter(company=company, user=actor).values_list("id", flat=True).first()
    if request.employee.membership_id == actor_membership_id:
        raise ValidationError({"request": "An employee cannot approve their own leave request."})
    if not approve and not (comment or "").strip():
        raise ValidationError({"comment": "A rejection comment is required."})
    leave_year = leave_year_for(company=company, target_date=request.start_date)
    balance = sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year)
    policy = get_leave_policy(company)
    if approve and not _balance_allowed(policy=policy, leave_type=request.leave_type) and balance.available_days + request.duration < request.duration:
        raise ValidationError({"balance": "There is no longer enough available leave balance."})
    previous_status = request.status
    new_status = LeaveRequest.Status.APPROVED if approve else LeaveRequest.Status.REJECTED
    request.status = new_status
    request.decided_at = timezone.now()
    request.decided_by = actor
    request.decision_comment = (comment or "").strip()
    request.save(update_fields=["status", "decided_at", "decided_by", "decision_comment", "updated_at"])
    _record_leave_history(request=request, actor=actor, new_status=new_status, comment=request.decision_comment, previous_status=previous_status)
    sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year)
    notifications.leave_decided(request, actor=actor)
    return request


@transaction.atomic
def cancel_leave_request(*, request_id, company, actor, can_cancel_approved=False):
    request = LeaveRequest.objects.select_for_update().select_related("employee", "leave_type").get(pk=request_id, company=company)
    is_owner = request.employee.membership_id and request.employee.membership.user_id == actor.id
    if request.status == LeaveRequest.Status.PENDING and not (
            is_owner and actor_employee_scope(company=company, actor=actor,
                permission="hrms.leave.request").filter(pk=request.employee_id).exists()):
        raise LeaveRequest.DoesNotExist
    if request.status == LeaveRequest.Status.APPROVED and not (can_cancel_approved and actor_employee_scope(company=company, actor=actor, permission="hrms.leave.manage").filter(pk=request.employee_id).exists()):
        raise LeaveRequest.DoesNotExist
    if request.status not in {LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED}:
        raise ValidationError({"status": "This leave request is already decided or cancelled."})
    previous_status = request.status
    request.status = LeaveRequest.Status.CANCELLED
    request.decided_at = timezone.now()
    request.decided_by = actor
    request.save(update_fields=["status", "decided_at", "decided_by", "updated_at"])
    _record_leave_history(request=request, actor=actor, new_status=LeaveRequest.Status.CANCELLED, previous_status=previous_status)
    sync_leave_balance(company=company, employee=request.employee, leave_type=request.leave_type, leave_year=leave_year_for(company=company, target_date=request.start_date))
    notifications.leave_cancelled(request, actor=actor, previous_status=previous_status)
    return request


def ensure_leave_balances(*, company, employees, leave_year):
    # Ensure balances exist without resetting historical allocations.
    active_types = LeaveType.objects.filter(company=company, is_active=True)
    for employee in employees:
        for leave_type in active_types:
            sync_leave_balance(
                company=company, employee=employee, leave_type=leave_type, leave_year=leave_year,
            )
