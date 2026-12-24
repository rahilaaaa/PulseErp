import logging

from django.db import transaction
from django.utils import timezone

from apps.notifications.services import notify, users_with_permission
from apps.authorization.access import get_company_permissions

from .models import LeaveRequest


logger = logging.getLogger(__name__)

HR_APPROVER_PERMISSION = "hrms.leave.decide"


# ---- people ------------------------------------------------------------

def _user_of(employee):
    if employee is None or employee.membership_id is None:
        return None
    return employee.membership.user


def employee_user(request):
    return _user_of(request.employee)


def manager_user(request):
    manager = request.reporting_manager
    if manager is None or manager.membership_id is None or manager.membership.status != "active":
        return None
    return _user_of(manager)


def employee_name(employee):
    return f"{employee.first_name} {employee.last_name}".strip()


def hr_approver_users(*, company, request=None, exclude_user_ids=()):
    """Active members who can decide leave (owners included)."""
    from .services.scope import decision_employees
    return [
        user for user in users_with_permission(company, HR_APPROVER_PERMISSION)
        if user.pk not in exclude_user_ids and request is not None
        and decision_employees(company=company, actor=user).filter(pk=request.employee_id).exists()
    ]


def leave_audiences(request):
    """(requester, approvers, fyi_manager).

    The manager chosen on the request gets FYI updates only when they are
    not already an approver, so nobody is told the same thing twice.
    """
    requester = employee_user(request)
    exclude = {requester.pk} if requester else set()
    approvers = hr_approver_users(company=request.company, request=request, exclude_user_ids=exclude)
    manager = manager_user(request)
    if manager is not None and (manager.pk in exclude or manager in approvers):
        manager = None
    return requester, approvers, manager


# ---- links (relative frontend paths) -----------------------------------

def leave_link(request_id, audience):
    return {
        "hr": f"/hrms/leave/approvals?request={request_id}",
        "manager": f"/hrms/leave/manage?request={request_id}",
        "employee": f"/hrms/leave?request={request_id}",
    }[audience]


def _current_leave_link(*, user, request, audience):
    if user is None:
        return "/hrms"
    permissions = get_company_permissions(user=user, company=request.company)
    if audience == "employee" and "hrms.leave.view" in permissions:
        return leave_link(request.pk, "employee")
    if audience == "hr" and "hrms.leave.view" in permissions:
        return leave_link(request.pk, "hr")
    return "/hrms"


def leave_action_url(*, audience, request_id=None):
    """Full URL for the leave emails."""
    from django.conf import settings

    if request_id is None:
        path = "/hrms/leave/approvals" if audience == "hr" else "/hrms/leave"
    else:
        path = leave_link(request_id, audience)
    return f"{settings.FRONTEND_URL}{path}"


def _leave_summary(request):
    if request.start_date == request.end_date:
        dates = f"{request.start_date:%d %b %Y}"
    else:
        dates = f"{request.start_date:%d %b} – {request.end_date:%d %b %Y}"
    return f"{request.leave_type.name} · {dates} ({request.duration} day(s))"


# ---- leave -------------------------------------------------------------

def leave_submitted(request):
    """A pending request: approvers must act; the manager is informed."""
    requester, approvers, manager = leave_audiences(request)
    name = employee_name(request.employee)
    summary = _leave_summary(request)
    notify(
        event_type="hrms.leave.approval_requested", company=request.company,
        recipients=approvers, actor=requester, send_email=False,
        title=f"{name} requested leave", body=summary,
        link=leave_link(request.pk, "hr") if all("hrms.leave.view" in get_company_permissions(user=user, company=request.company) for user in approvers) else "/hrms",
    )
    notify(
        event_type="hrms.leave.team_update", company=request.company,
        recipients=[manager], actor=requester, send_email=False,
        title="A team member applied for leave", body="A leave request was submitted.",
        link="/hrms",
    )
    schedule_leave_submitted(request)


def leave_decided(request, actor=None):
    """Approved or rejected (by HR, or automatically by policy)."""
    requester, _approvers, manager = leave_audiences(request)
    outcome = "approved" if request.status == LeaveRequest.Status.APPROVED else "rejected"
    summary = _leave_summary(request)
    comment = f"\nComment: {request.decision_comment}" if request.decision_comment else ""
    notify(
        event_type="hrms.leave.decided", company=request.company,
        recipients=[requester], actor=actor, send_email=False,
        title=f"Your leave request was {outcome}", body=summary + comment,
        link=_current_leave_link(user=requester, request=request, audience="employee"),
    )
    notify(
        event_type="hrms.leave.team_update", company=request.company,
        recipients=[manager], actor=actor, send_email=False,
        title=f"A team leave request was {outcome}", body="A leave decision was recorded.",
        link="/hrms",
    )
    schedule_leave_decided(request)


def leave_cancelled(request, *, actor, previous_status):
    """Withdrawn by the employee while pending, or approved leave cancelled by HR."""
    requester, approvers, manager = leave_audiences(request)
    name = employee_name(request.employee)
    summary = _leave_summary(request)
    if previous_status == LeaveRequest.Status.PENDING:
        notify(
            event_type="hrms.leave.withdrawn", company=request.company,
            recipients=approvers, actor=actor,
            title=f"{name} withdrew a leave request", body=summary,
            link=leave_link(request.pk, "hr") if all("hrms.leave.view" in get_company_permissions(user=user, company=request.company) for user in approvers) else "/hrms",
        )
        notify(event_type="hrms.leave.withdrawn", company=request.company,
            recipients=[manager], actor=actor, title="A team leave request was withdrawn",
            body="A leave request was withdrawn.", link="/hrms")
        return
    notify(
        event_type="hrms.leave.cancelled", company=request.company,
        recipients=[requester], actor=actor,
        title="Your approved leave was cancelled", body=summary,
        link=_current_leave_link(user=requester, request=request, audience="employee"),
    )
    notify(
        event_type="hrms.leave.team_update", company=request.company,
        recipients=[manager], actor=actor,
        title="A team leave request was cancelled", body="A leave cancellation was recorded.",
        link="/hrms",
    )


# ---- attendance, employees, holidays -----------------------------------

def attendance_corrected(record, *, actor, previous_check_in, previous_check_out, reason, tz):
    def fmt(value):
        return timezone.localtime(value, tz).strftime("%H:%M") if value else "—"

    notify(
        event_type="hrms.attendance.corrected", company=record.company,
        recipients=[_user_of(record.employee)], actor=actor,
        title=f"Your attendance for {record.attendance_date:%d %b %Y} was corrected",
        body=(
            f"Check-in {fmt(previous_check_in)} → {fmt(record.check_in_at)}, "
            f"check-out {fmt(previous_check_out)} → {fmt(record.check_out_at)}.\nReason: {reason}"
        ),
        link=f"/hrms/attendance?record={record.pk}",
    )


def manager_assigned(employee, *, actor):
    manager = employee.reporting_manager
    if manager is None:
        return
    notify(
        event_type="hrms.employee.manager_assigned", company=employee.company,
        recipients=[_user_of(manager)], actor=actor,
        title=f"{employee_name(employee)} now reports to you",
        link=f"/hrms/employees/{employee.pk}",
    )
    notify(
        event_type="hrms.employee.manager_assigned", company=employee.company,
        recipients=[_user_of(employee)], actor=actor,
        title=f"Your reporting manager is now {employee_name(manager)}",
        link="/hrms",
    )


def holiday_announced(holiday, *, actor, created):
    if holiday.date < timezone.localdate():
        return  # past holidays are record-keeping, not news
    verb = "New holiday" if created else "Holiday updated"
    notify(
        event_type="hrms.holiday.announced", company=holiday.company,
        recipients=users_with_permission(holiday.company, "hrms.holiday.view"),
        actor=actor,
        title=f"{verb}: {holiday.name}",
        body=f"{holiday.date:%A, %d %B %Y}",
        link="/hrms",
    )


# ---- leave emails (Celery) ---------------------------------------------

def _queue_after_commit(task, request_id):
    """Queue an email task once the request's transaction has committed.

    The leave change is already saved, so a broker outage must not turn the
    API response into an error. The failure is logged instead.
    """

    def queue():
        try:
            task.delay(request_id)
        except Exception:
            logger.exception("Could not queue leave email task for request %s", request_id)

    transaction.on_commit(queue)


def schedule_leave_submitted(leave_request):
    from .tasks import notify_leave_submitted

    _queue_after_commit(notify_leave_submitted, leave_request.pk)


def schedule_leave_decided(leave_request):
    from .tasks import notify_leave_decided

    _queue_after_commit(notify_leave_decided, leave_request.pk)
