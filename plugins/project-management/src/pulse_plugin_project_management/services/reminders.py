"""Deadline reminders for open tasks, run by the Celery beat schedule.

Eligibility: the task is not completed or cancelled, its project is open,
the assignee is an active company member and an active project member, and
the company has Project Management installed, enabled and entitled.

Exactly-once: each reminder is recorded in TaskDeadlineReminder before it is
notified. The unique constraint there holds across retries, overlapping
runs and the in-app preference, so a repeated run sends nothing new.

Dates are company-local. Upcoming reminders are sent once per due date
inside the lead window; overdue reminders once per company-local day.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.company_modules.services.availability import module_available_for_company
from apps.memberships.models import CompanyMembership
from apps.notifications.services import notify

from ..dates import company_today
from ..models import ProjectMember, Task, TaskDeadlineReminder
from .locking import OPEN_PROJECT_STATUSES

logger = logging.getLogger(__name__)

MODULE_KEY = "project_management"
DUE_SOON_EVENT = "project_management.task.due_soon"
OVERDUE_EVENT = "project_management.task.overdue"


def _lead_days():
    return max(0, int(getattr(settings, "PROJECT_MANAGEMENT_DEADLINE_REMINDER_LEAD_DAYS", 1)))


def _companies_with_module():
    company_ids = CompanyModule.objects.filter(
        module_key=MODULE_KEY, status=CompanyModule.Status.INSTALLED, is_enabled=True,
    ).values_list("company_id", flat=True)
    return Company.objects.filter(pk__in=company_ids, status=Company.Status.ACTIVE).order_by("pk")


def send_deadline_reminders(now=None):
    """Send every due reminder across companies. Returns a summary dict.

    One company's failure is logged and does not stop the others.
    """
    now = now or timezone.now()
    summary = {"companies": 0, "sent": 0, "failed_companies": 0, "failed_tasks": 0}
    for company in _companies_with_module():
        try:
            if not module_available_for_company(company, MODULE_KEY):
                continue
            company_summary = _remind_company(company, now)
        except Exception:
            summary["failed_companies"] += 1
            logger.exception("Project Management deadline reminders failed for company %s", company.pk)
            continue
        summary["companies"] += 1
        summary["sent"] += company_summary["sent"]
        summary["failed_tasks"] += company_summary["failed_tasks"]
    return summary


def _remind_company(company, now):
    today = company_today(company, now)
    window_end = today + timedelta(days=_lead_days())
    candidates = (
        Task.objects.filter(
            project__company=company,
            project__status__in=OPEN_PROJECT_STATUSES,
            due_date__isnull=False,
            due_date__lte=window_end,
        )
        .exclude(status__in=[Task.Status.COMPLETED, Task.Status.CANCELLED])
        .select_related("project", "assignee__user")
        .order_by("due_date", "pk")
    )
    # Active project membership is checked against one query, not per task.
    active_pairs = set(
        ProjectMember.objects.filter(
            project__company=company, removed_at__isnull=True, membership__isnull=False,
        ).values_list("project_id", "membership_id")
    )
    summary = {"sent": 0, "failed_tasks": 0}
    for task in candidates:
        membership = task.assignee
        if membership is None or membership.status != CompanyMembership.Status.ACTIVE:
            continue
        if not membership.user.is_active or (task.project_id, membership.pk) not in active_pairs:
            continue
        try:
            if task.due_date < today:
                sent = _record_and_notify(
                    company=company, task=task, membership=membership,
                    kind=TaskDeadlineReminder.Kind.OVERDUE, period=today, event_type=OVERDUE_EVENT,
                    title="Task overdue", body=f"{task.title} was due on {task.due_date:%d %b %Y}.",
                )
            else:
                sent = _record_and_notify(
                    company=company, task=task, membership=membership,
                    kind=TaskDeadlineReminder.Kind.DUE_SOON, period=task.due_date, event_type=DUE_SOON_EVENT,
                    title="Task due soon", body=f"{task.title} is due on {task.due_date:%d %b %Y}.",
                )
        except Exception:
            summary["failed_tasks"] += 1
            logger.exception("Deadline reminder failed for task %s", task.pk)
            continue
        summary["sent"] += sent
    return summary


def _record_and_notify(*, company, task, membership, kind, period, event_type, title, body):
    """Record the reminder and notify in one transaction.

    get_or_create resolves a concurrent insert itself, and other errors are
    raised, so nothing unexpected is swallowed. The notification is delivered
    only after this transaction commits.
    """
    with transaction.atomic():
        _, created = TaskDeadlineReminder.objects.get_or_create(
            task=task, kind=kind, period_date=period,
            recipient_membership_id_snapshot=membership.pk,
        )
        if not created:
            return 0
        notify(
            event_type=event_type, company=company, recipients=[membership.user],
            title=title, body=body, link=f"/projects/tasks/{task.pk}",
            dedupe_key=f"pm-deadline:{task.pk}:{kind}:{period.isoformat()}:{membership.pk}",
        )
    return 1
