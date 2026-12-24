import logging
from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from apps.notifications.services import wants_email
from apps.authorization.access import get_company_permissions
from apps.company_modules.services.availability import module_available_for_company
from apps.memberships.models import CompanyMembership

from .models import LeaveRequest
from .notifications import leave_action_url, leave_audiences
from .repositories import load_leave_request

# Email audience -> the notification event whose email preference applies.
AUDIENCE_EVENTS = {
    "hr": "hrms.leave.approval_requested",
    "manager": "hrms.leave.team_update",
    "employee": "hrms.leave.decided",
}


def _queue(request, kind, audience, user, outcome=""):
    if user is not None and user.email and wants_email(user, AUDIENCE_EVENTS[audience]):
        send_leave_email.delay(request.pk, kind, audience, user.pk, outcome)


logger = logging.getLogger(__name__)

TEMPLATE_DIR = "pulse_plugin_hrms/emails"


def _display_name(employee):
    return f"{employee.first_name} {employee.last_name}".strip()


def _user_name(user):
    return user.first_name or user.email


def _email_context(request, *, recipient_user, audience, outcome=""):
    can_open_legacy_page = "hrms.leave.view" in get_company_permissions(
        user=recipient_user, company=request.company)
    return {
        "recipient_name": _user_name(recipient_user),
        "audience": audience,
        "employee_name": _display_name(request.employee),
        "leave_type": request.leave_type.name,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "duration": request.duration,
        "reason": request.reason if audience in {"hr", "employee"} else "",
        "outcome": outcome,
        "decision_comment": request.decision_comment,
        "action_url": leave_action_url(audience=audience, request_id=request.pk)
            if audience != "manager" and can_open_legacy_page else f"{settings.FRONTEND_URL}/hrms",
    }


def _subject(kind, audience, employee_name, outcome):
    if kind == "submitted":
        if audience == "hr":
            return f"Leave request needs approval: {employee_name}"
        return f"{employee_name} applied for leave"
    if audience == "employee":
        return f"Your leave request was {outcome}"
    return f"Leave request {outcome}: {employee_name}"


@shared_task(
    bind=True,
    autoretry_for=(SMTPException, OSError),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def send_leave_email(self, leave_request_id, kind, audience, recipient_user_id, outcome=""):
    """Send one leave email. kind is 'submitted' or 'decided'."""
    from apps.accounts.models import User

    request = load_leave_request(leave_request_id)
    recipient = User.objects.filter(pk=recipient_user_id).first()
    if request is None or recipient is None or not recipient.email:
        return
    if not module_available_for_company(request.company, "hrms"):
        return
    if not CompanyMembership.objects.filter(company=request.company, user=recipient,
            status=CompanyMembership.Status.ACTIVE).exists():
        return
    if audience == "hr":
        from .services.scope import decision_employees
        if kind != "submitted" or request.status != LeaveRequest.Status.PENDING or not decision_employees(
                company=request.company, actor=recipient).filter(pk=request.employee_id).exists():
            return
    elif audience == "manager":
        if request.reporting_manager_id is None or request.reporting_manager.membership_id is None or request.reporting_manager.membership.user_id != recipient.pk:
            return
    elif audience == "employee":
        if request.employee.membership_id is None or request.employee.membership.user_id != recipient.pk:
            return
    else:
        return

    context = _email_context(request, recipient_user=recipient, audience=audience, outcome=outcome)
    template = "leave_submitted" if kind == "submitted" else "leave_decided"

    text_body = render_to_string(f"{TEMPLATE_DIR}/{template}.txt", context)
    html_body = render_to_string(f"{TEMPLATE_DIR}/{template}.html", context)

    message = EmailMultiAlternatives(
        subject=_subject(kind, audience, context["employee_name"], outcome),
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient.email],
    )
    message.attach_alternative(html_body, "text/html")
    message.send()


@shared_task
def auto_checkout_open_sessions():
    """Scheduled by Celery beat. Closes sessions still open after midnight."""
    from .services.attendance import auto_checkout_open_sessions as close_open_sessions

    return close_open_sessions()


@shared_task
def notify_leave_submitted(leave_request_id):
    request = load_leave_request(leave_request_id)
    if request is None or request.status != LeaveRequest.Status.PENDING:
        return

    _requester, approvers, manager = leave_audiences(request)
    for hr_user in approvers:
        _queue(request, "submitted", "hr", hr_user)
    _queue(request, "submitted", "manager", manager)


@shared_task
def notify_leave_decided(leave_request_id):
    request = load_leave_request(leave_request_id)
    if request is None or request.status not in {LeaveRequest.Status.APPROVED, LeaveRequest.Status.REJECTED}:
        return

    outcome = "approved" if request.status == LeaveRequest.Status.APPROVED else "rejected"
    requester, _approvers, manager = leave_audiences(request)
    _queue(request, "decided", "employee", requester, outcome)
    _queue(request, "decided", "manager", manager, outcome)
