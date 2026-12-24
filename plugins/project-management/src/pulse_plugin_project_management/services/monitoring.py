"""Read-only monitoring: overview, project progress, calendar, workload, reports.

Every figure here is computed from the caller's visible task and project sets,
so aggregates never reveal records the caller could not open. Page access is
checked by permission; record visibility comes from the scope; actions are not
part of this module.

Date fields used by each view:
- Overview, progress and overdue: task due_date, company-local "today".
- Calendar: task due_date and project due_date within the requested range.
- Workload: task due_date when a range is given (open tasks otherwise).
- Project progress report: project due_date range.
- Task status report: task due_date range (undated tasks only without a range).
- Submission report: submitted_at range.
"""

from dataclasses import dataclass

from django.utils.dateparse import parse_date
from rest_framework.exceptions import PermissionDenied, ValidationError

from datetime import datetime, time, timedelta

from apps.authorization.access import get_company_permissions
from apps.memberships.models import CompanyMembership

from .. import repositories
from ..dates import company_today, company_zone, upcoming_window_end
from ..models import TaskSubmission

PERM = "project_management."
OVERVIEW_PERMISSION = PERM + "overview.view"
CALENDAR_PERMISSION = PERM + "calendar.view"
REPORTS_PERMISSION = PERM + "reports.view"
WORKLOAD_PERMISSION = PERM + "workload.view"

TASK_VIEW_PERMISSIONS = {PERM + "tasks.view_own", PERM + "tasks.view_project", PERM + "tasks.view_all"}
SUBMISSION_VIEW_PERMISSIONS = {
    PERM + "submissions.view_own", PERM + "submissions.view_project", PERM + "submissions.view_all",
    PERM + "submissions.review",
}
SUBMISSION_STATES = ("draft", "awaiting_review", "approved", "changes_requested")

MAX_CALENDAR_DAYS = 62
CALENDAR_ITEM_LIMIT = 500
CALENDAR_UPCOMING_LIMIT = 20
CALENDAR_OVERDUE_LIMIT = 50
OVERVIEW_UPCOMING_LIMIT = 10
PROJECT_LIST_LIMIT = 10


@dataclass
class Scope:
    company: object
    membership: object
    permissions: frozenset
    today: object
    window_end: object
    tasks: object
    projects: object
    all_tasks: bool = False

    @property
    def task_scope(self):
        """"all" when figures cover every task in the project, otherwise "visible".

        Restricted callers see progress and counts for their visible tasks only,
        so the payload says so rather than letting a partial figure look complete.
        """
        return "all" if self.all_tasks else "visible"

    def require(self, codename):
        if codename not in self.permissions:
            raise PermissionDenied("You do not have permission to view this page.")


def build_scope(*, company, membership, actor):
    permissions = frozenset(get_company_permissions(user=actor, company=company))
    view_all_tasks = PERM + "tasks.view_all" in permissions
    tasks = repositories.visible_tasks(
        company=company, membership=membership,
        view_own=PERM + "tasks.view_own" in permissions,
        view_project=PERM + "tasks.view_project" in permissions,
        view_all=view_all_tasks,
    )
    if view_all_tasks or PERM + "projects.view_all" in permissions:
        projects = repositories.projects_for_company(company=company)
    elif permissions & {PERM + "projects.view_own", PERM + "tasks.view_project", PERM + "tasks.view_own"}:
        projects = repositories.visible_projects(company=company, membership=membership, view_all=False)
    else:
        projects = repositories.projects_for_company(company=company).none()
    today = company_today(company)
    return Scope(
        company=company, membership=membership, permissions=permissions,
        today=today, window_end=upcoming_window_end(today),
        tasks=tasks, projects=projects, all_tasks=view_all_tasks,
    )


def parse_date_param(value, field):
    if not value:
        return None
    try:
        parsed = parse_date(value)
    except ValueError:
        parsed = None  # well-formed but impossible, such as month 13
    if parsed is None:
        raise ValidationError({field: "Use a real date in YYYY-MM-DD format."})
    return parsed


def date_range_params(params):
    """Parse due_after/due_before, rejecting an inverted range."""
    after = parse_date_param(params.get("due_after", ""), "due_after")
    before = parse_date_param(params.get("due_before", ""), "due_before")
    if after and before and before < after:
        raise ValidationError({"due_before": "The end date cannot be earlier than the start date."})
    return after, before


def person_name(membership):
    if membership is None or membership.user is None:
        return None
    user = membership.user
    return user.get_full_name().strip() or user.email


def task_brief(task):
    return {
        "id": str(task.pk),
        "code": task.code,
        "title": task.title,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date,
        "project_id": str(task.project_id),
        "project_name": task.project.name,
        "project_code": task.project.code,
        "assignee_name": person_name(task.assignee),
    }


def task_totals_payload(totals):
    """Map partitioned metric counts onto the names used by the API."""
    total = (
        totals["todo"] + totals["in_progress"] + totals["in_review"]
        + totals["changes_requested"] + totals["completed"]
    )
    completed = totals["completed"]
    return {
        "total": total,
        "pending": totals["todo"],
        "in_progress": totals["in_progress"],
        "awaiting_review": totals["in_review"],
        "requiring_changes": totals["changes_requested"],
        "completed": completed,
        "cancelled": totals["cancelled"],
        "open": totals["open"],
        "overdue": totals["overdue"],
        "upcoming": totals["upcoming"],
        "progress_percent": round(completed * 100 / total) if total else 0,
    }


def _limited(queryset, limit):
    return [task_brief(task) for task in queryset.select_related("project", "assignee__user")[:limit]]


def overview(scope):
    totals = repositories.task_metric_totals(scope.tasks, today=scope.today, window_end=scope.window_end)
    upcoming = repositories.filter_task_bucket(
        scope.tasks, "upcoming", today=scope.today, window_end=scope.window_end,
    ).order_by("due_date", "code")
    return {
        "today": scope.today,
        "upcoming_until": scope.window_end,
        "task_scope": scope.task_scope,
        "tasks": task_totals_payload(totals),
        "upcoming": _limited(upcoming, OVERVIEW_UPCOMING_LIMIT),
    }


def project_progress(scope, project):
    """Progress and deadlines for one project, limited to the caller's visible tasks."""
    tasks = scope.tasks.filter(project=project)
    totals = repositories.task_metric_totals(tasks, today=scope.today, window_end=scope.window_end)
    overdue = repositories.filter_task_bucket(tasks, "overdue", today=scope.today, window_end=scope.window_end)
    upcoming = repositories.filter_task_bucket(tasks, "upcoming", today=scope.today, window_end=scope.window_end)
    return {
        "today": scope.today,
        "upcoming_until": scope.window_end,
        "task_scope": scope.task_scope,
        "tasks": task_totals_payload(totals),
        "overdue": _limited(overdue.order_by("due_date", "code"), PROJECT_LIST_LIMIT),
        "upcoming": _limited(upcoming.order_by("due_date", "code"), PROJECT_LIST_LIMIT),
    }


def workload_memberships(scope, *, project_id="", due_after=None, due_before=None):
    """Page of employees with visible work. Returns (memberships, tasks, projects)."""
    scope.require(WORKLOAD_PERMISSION)
    tasks = scope.tasks
    projects = scope.projects
    if project_id:
        tasks = tasks.filter(project_id=project_id)
        projects = projects.filter(pk=project_id)
    if due_after:
        tasks = tasks.filter(due_date__gte=due_after)
    if due_before:
        tasks = tasks.filter(due_date__lte=due_before)
    memberships = repositories.workload_memberships(company=scope.company, tasks=tasks, projects=projects)
    return memberships, tasks, projects


def workload_rows(scope, memberships, *, tasks, projects):
    """Counts for one page of employees: two grouped queries regardless of page size."""
    ids = [membership.pk for membership in memberships]
    totals = repositories.task_metric_totals_by(
        tasks, "assignee_membership_id_snapshot", keys=ids,
        today=scope.today, window_end=scope.window_end,
    )
    project_counts = repositories.project_counts_by_member(projects=projects, membership_ids=ids)
    rows = []
    for membership in memberships:
        counts = totals.get(membership.pk, {})
        rows.append({
            "membership_id": membership.pk,
            "name": person_name(membership),
            "email": membership.user.email,
            "assigned_projects": project_counts.get(membership.pk, 0),
            "active_tasks": counts.get("open", 0),
            "awaiting_review": counts.get("in_review", 0),
            "requiring_changes": counts.get("changes_requested", 0),
            "completed": counts.get("completed", 0),
            "overdue": counts.get("overdue", 0),
            "upcoming": counts.get("upcoming", 0),
        })
    return rows


def project_member_workload(scope, project):
    """Workload of the project's active members, counted on this project's visible tasks.

    Visible to people with the workload permission and to the project manager.
    Returns None when the caller may not see it.
    """
    if WORKLOAD_PERMISSION not in scope.permissions and scope.membership.pk != project.manager_id:
        return None
    memberships = CompanyMembership.objects.filter(
        pk__in=repositories.active_project_member_ids(projects=scope.projects.filter(pk=project.pk)),
    ).select_related("user").order_by("user__first_name", "user__last_name", "pk")
    tasks = scope.tasks.filter(project=project)
    projects = scope.projects.filter(pk=project.pk)
    return workload_rows(scope, memberships, tasks=tasks, projects=projects)


def calendar(scope, *, start, end, project_id="", status=""):
    scope.require(CALENDAR_PERMISSION)
    if end < start:
        raise ValidationError({"end": "The end date cannot be earlier than the start date."})
    if (end - start).days > MAX_CALENDAR_DAYS:
        raise ValidationError({"end": f"Request at most {MAX_CALENDAR_DAYS} days at a time."})

    tasks = scope.tasks
    projects = scope.projects
    if project_id:
        tasks = tasks.filter(project_id=project_id)
        projects = projects.filter(pk=project_id)
    if status:
        tasks = tasks.filter(status=status)

    dated_tasks = repositories.calendar_tasks(tasks, start=start, end=end)
    dated_projects = repositories.calendar_projects(projects, start=start, end=end)
    task_items = [
        {
            "kind": "task", "id": str(task.pk), "code": task.code, "title": task.title,
            "date": task.due_date, "status": task.status, "priority": task.priority,
            "project_id": str(task.project_id), "project_name": task.project.name,
            "assignee_name": person_name(task.assignee),
        }
        for task in dated_tasks.select_related("project", "assignee__user")[:CALENDAR_ITEM_LIMIT]
    ]
    project_items = [
        {
            "kind": "project", "id": str(project.pk), "code": project.code, "title": project.name,
            "date": project.due_date, "status": project.status, "priority": project.priority,
            "project_id": str(project.pk), "project_name": project.name, "assignee_name": None,
        }
        for project in dated_projects[:CALENDAR_ITEM_LIMIT]
    ]
    upcoming = repositories.filter_task_bucket(
        tasks, "upcoming", today=scope.today, window_end=scope.window_end,
    ).order_by("due_date", "code")
    overdue = repositories.filter_task_bucket(
        tasks, "overdue", today=scope.today, window_end=scope.window_end,
    ).order_by("due_date", "code")
    return {
        "start": start,
        "end": end,
        "today": scope.today,
        "items": task_items + project_items,
        "upcoming": _limited(upcoming, CALENDAR_UPCOMING_LIMIT),
        "overdue": _limited(overdue, CALENDAR_OVERDUE_LIMIT),
    }


def report_project_progress(scope, *, project_id="", status="", due_after=None, due_before=None):
    scope.require(REPORTS_PERMISSION)
    projects = scope.projects
    if project_id:
        projects = projects.filter(pk=project_id)
    if status:
        projects = projects.filter(status=status)
    if due_after:
        projects = projects.filter(due_date__gte=due_after)
    if due_before:
        projects = projects.filter(due_date__lte=due_before)
    projects = projects.order_by("due_date", "code", "pk")
    return projects, scope.tasks


def report_project_rows(scope, projects, tasks):
    ids = [project.pk for project in projects]
    totals = repositories.task_metric_totals_by(
        tasks, "project_id", keys=ids, today=scope.today, window_end=scope.window_end,
    )
    rows = []
    for project in projects:
        payload = task_totals_payload(totals.get(project.pk, _empty_totals()))
        rows.append({
            "project_id": str(project.pk),
            "code": project.code,
            "name": project.name,
            "status": project.status,
            "due_date": project.due_date,
            "total_tasks": payload["total"],
            "completed_tasks": payload["completed"],
            "progress_percent": payload["progress_percent"],
            "pending": payload["pending"],
            "in_progress": payload["in_progress"],
            "awaiting_review": payload["awaiting_review"],
            "requiring_changes": payload["requiring_changes"],
            "overdue": payload["overdue"],
            "upcoming": payload["upcoming"],
        })
    return rows


def _empty_totals():
    return {key: 0 for key in (
        "todo", "in_progress", "in_review", "changes_requested", "completed",
        "cancelled", "open", "overdue", "upcoming",
    )}


def report_task_status(scope, *, project_id="", status="", assignee_id="", due_after=None, due_before=None):
    scope.require(REPORTS_PERMISSION)
    tasks = _filter_tasks_for_report(scope.tasks, project_id=project_id, assignee_id=assignee_id, due_after=due_after, due_before=due_before)
    if status:
        tasks = tasks.filter(status=status)
    summary = task_totals_payload(
        repositories.task_metric_totals(tasks, today=scope.today, window_end=scope.window_end),
    )
    summary["task_scope"] = scope.task_scope
    return tasks.select_related("project", "assignee__user").order_by("due_date", "code"), summary


def report_overdue_tasks(scope, *, project_id="", assignee_id="", due_after=None, due_before=None):
    scope.require(REPORTS_PERMISSION)
    tasks = _filter_tasks_for_report(scope.tasks, project_id=project_id, assignee_id=assignee_id, due_after=due_after, due_before=due_before)
    overdue = repositories.filter_task_bucket(tasks, "overdue", today=scope.today, window_end=scope.window_end)
    return (
        overdue.select_related("project", "assignee__user").order_by("due_date", "code"),
        {"count": overdue.count(), "as_of": scope.today},
    )


def _filter_tasks_for_report(tasks, *, project_id, assignee_id, due_after, due_before):
    if project_id:
        tasks = tasks.filter(project_id=project_id)
    if assignee_id:
        tasks = tasks.filter(assignee_membership_id_snapshot=assignee_id)
    if due_after:
        tasks = tasks.filter(due_date__gte=due_after)
    if due_before:
        tasks = tasks.filter(due_date__lte=due_before)
    return tasks


def report_submissions(scope, *, project_id="", state="", submitted_after=None, submitted_before=None):
    scope.require(REPORTS_PERMISSION)
    if not (scope.permissions & SUBMISSION_VIEW_PERMISSIONS):
        raise PermissionDenied("You do not have permission to view submissions.")
    if state and state not in SUBMISSION_STATES:
        raise ValidationError({"state": "Choose draft, awaiting_review, approved or changes_requested."})
    submissions = TaskSubmission.objects.filter(task_id__in=repositories.project_visible_task_ids(scope.tasks))
    if project_id:
        submissions = submissions.filter(task__project_id=project_id)
    if submitted_after or submitted_before:
        # Company-local day bounds: the end day is included, the next midnight is excluded.
        zone = company_zone(scope.company)
        if submitted_after:
            submissions = submissions.filter(submitted_at__gte=datetime.combine(submitted_after, time.min, zone))
        if submitted_before:
            next_day = datetime.combine(submitted_before + timedelta(days=1), time.min, zone)
            submissions = submissions.filter(submitted_at__lt=next_day)
    summary = repositories.submission_review_totals(submissions)
    if state == "draft":
        submissions = submissions.filter(status=TaskSubmission.Status.DRAFT)
    elif state == "awaiting_review":
        submissions = submissions.filter(status=TaskSubmission.Status.SUBMITTED, review__isnull=True)
    elif state == "approved":
        submissions = submissions.filter(review__decision="approved")
    elif state == "changes_requested":
        submissions = submissions.filter(review__decision="changes_requested")
    return submissions.select_related("task__project", "subject__user", "review").order_by("-submitted_at", "-pk"), summary


def submission_row(submission):
    review = getattr(submission, "review", None)
    return {
        "id": submission.pk,
        "task_id": str(submission.task_id),
        "task_code": submission.task.code,
        "task_title": submission.task.title,
        "project_id": str(submission.task.project_id),
        "project_name": submission.task.project.name,
        "subject_name": person_name(submission.subject),
        "version": submission.version,
        "status": submission.status,
        "review_decision": review.decision if review else None,
        "submitted_at": submission.submitted_at,
        "decided_at": review.decided_at if review else None,
    }
