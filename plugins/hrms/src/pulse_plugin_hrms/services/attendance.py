import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import notifications
from ..models import AttendanceCorrection, AttendanceRecord, Employee
from .scope import actor_employee_scope


def _require_personal_action(*, company, membership, permission):
    from apps.authorization.access import has_company_permission
    from apps.company_modules.services.availability import module_available_for_company
    from apps.memberships.models import CompanyMembership
    if (membership.company_id != company.pk or membership.status != CompanyMembership.Status.ACTIVE
            or company.status != "active" or not module_available_for_company(company, "hrms")
            or not has_company_permission(user=membership.user, company=company, permission=permission)):
        raise ValidationError({"permission": "Attendance action is not authorized."})


logger = logging.getLogger("pulse_plugin_hrms.services")


def company_timezone(company):
    try:
        return ZoneInfo(company.timezone)
    except (ZoneInfoNotFoundError, AttributeError) as exc:
        raise ValidationError({"company": "The company timezone is invalid."}) from exc


def attendance_date_for(company, timestamp):
    return timezone.localtime(timestamp, company_timezone(company)).date()


def _active_employee_for_membership(*, company, membership):
    try:
        return Employee.objects.select_for_update().get(
            company=company,
            membership=membership,
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
    except Employee.DoesNotExist as exc:
        raise ValidationError({"employee": "No active HRMS employee record is linked to this membership."}) from exc


@transaction.atomic
def check_in_employee(*, company, membership):
    _require_personal_action(company=company, membership=membership, permission="hrms.attendance.check_in")
    employee = _active_employee_for_membership(company=company, membership=membership)
    open_record = AttendanceRecord.objects.select_for_update().filter(
        company=company, employee=employee, check_out_at__isnull=True,
    ).first()
    if open_record is not None:
        raise ValidationError({"attendance": "The employee is already checked in."})
    now = timezone.now()
    try:
        return AttendanceRecord.objects.create(
            company=company,
            employee=employee,
            check_in_at=now,
            attendance_date=attendance_date_for(company, now),
            status=AttendanceRecord.Status.INCOMPLETE,
        )
    except IntegrityError as exc:
        raise ValidationError({"attendance": "The employee is already checked in."}) from exc


@transaction.atomic
def check_out_employee(*, company, membership):
    _require_personal_action(company=company, membership=membership, permission="hrms.attendance.check_out")
    employee = _active_employee_for_membership(company=company, membership=membership)
    record = AttendanceRecord.objects.select_for_update().filter(
        company=company, employee=employee, check_out_at__isnull=True,
    ).first()
    if record is None:
        raise ValidationError({"attendance": "There is no open attendance session."})
    now = timezone.now()
    if now <= record.check_in_at:
        raise ValidationError({"attendance": "Check-out must be later than check-in."})
    record.check_out_at = now
    record.status = AttendanceRecord.Status.PRESENT
    record.save(update_fields=["check_out_at", "status", "updated_at"])
    return record


def auto_checkout_open_sessions(now=None):
    """Close sessions left open past midnight in the company's timezone.

    The recorded check-out is the midnight that ends the attendance date,
    not the moment this job runs. Returns how many sessions were closed.
    """
    now = now or timezone.now()
    closed = 0
    open_ids = list(
        AttendanceRecord.objects.filter(check_out_at__isnull=True).values_list("pk", flat=True)
    )
    for record_id in open_ids:
        try:
            if _auto_checkout_one(record_id, now):
                closed += 1
        except Exception:
            # One bad record (for example an invalid company timezone) must
            # not stop the other companies from being closed.
            logger.exception("Could not auto check-out attendance record %s", record_id)
    return closed


@transaction.atomic
def _auto_checkout_one(record_id, now):
    record = (
        AttendanceRecord.objects.select_for_update().select_related("company")
        .filter(pk=record_id, check_out_at__isnull=True).first()
    )
    if record is None:
        return False  # the employee checked out in the meantime
    tz = company_timezone(record.company)
    midnight = datetime.combine(
        record.attendance_date + timedelta(days=1), datetime.min.time(), tzinfo=tz,
    )
    if now < midnight:
        return False
    record.check_out_at = midnight
    record.status = AttendanceRecord.Status.PRESENT
    record.save(update_fields=["check_out_at", "status", "updated_at"])
    return True


@transaction.atomic
def correct_attendance(*, record, actor, check_in_at, check_out_at, reason):
    record = AttendanceRecord.objects.select_for_update().select_related("company").get(
        pk=record.pk, company=record.company)
    if not actor_employee_scope(company=record.company, actor=actor,
            permission="hrms.attendance.manage").filter(pk=record.employee_id).exists():
        raise ValidationError({"permission": "Attendance correction is not authorized."})
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A correction reason is required."})
    if check_out_at is not None and check_out_at <= check_in_at:
        raise ValidationError({"check_out_at": "Check-out must be later than check-in."})
    previous = {
        "check_in_at": record.check_in_at,
        "check_out_at": record.check_out_at,
    }
    correction = AttendanceCorrection.objects.create(
        company=record.company,
        attendance=record,
        actor=actor,
        previous_check_in_at=record.check_in_at,
        previous_check_out_at=record.check_out_at,
        new_check_in_at=check_in_at,
        new_check_out_at=check_out_at,
        reason=reason,
    )
    record.check_in_at = check_in_at
    record.check_out_at = check_out_at
    record.attendance_date = attendance_date_for(record.company, check_in_at)
    record.status = (
        AttendanceRecord.Status.PRESENT
        if check_out_at is not None
        else AttendanceRecord.Status.INCOMPLETE
    )
    record.save(update_fields=["check_in_at", "check_out_at", "attendance_date", "status", "updated_at"])
    notifications.attendance_corrected(
        record, actor=actor, reason=reason, tz=company_timezone(record.company),
        previous_check_in=previous["check_in_at"], previous_check_out=previous["check_out_at"],
    )
    return record, correction
