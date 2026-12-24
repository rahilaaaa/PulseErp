import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions
from .. import repositories
from ..dates import company_today, upcoming_window_end
from ..models import Project, Task
from . import monitoring
from .notify import notify_after_commit


def _permissions(actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, codename):
    if codename not in permissions:
        raise PermissionDenied("You do not have access to this Project Management capability.")


def _project_manageable(project, membership, permissions):
    return "project_management.projects.manage_all" in permissions or (
        "project_management.projects.manage_assigned" in permissions and project.manager_id == membership.pk
    )


def _visible_tasks(*, company, membership, permissions):
    return repositories.visible_tasks(
        company=company, membership=membership,
        view_own="project_management.tasks.view_own" in permissions,
        view_project="project_management.tasks.view_project" in permissions,
        view_all="project_management.tasks.view_all" in permissions,
    )


def list_tasks(*, company, membership, actor, search="", status="", priority="", project_id="", assignee_id="", due_before="", due_after="", mine=False, bucket="", ordering="due_date"):
    """Return (tasks, summary). The summary counts the caller's visible tasks after
    every filter except the bucket, so tab counts stay accurate."""
    permissions = _permissions(actor, company)
    if bucket and bucket not in repositories.TASK_BUCKETS:
        raise ValidationError({"bucket": "Unknown task group."})
    if ordering not in repositories.TASK_ORDERINGS:
        raise ValidationError({"ordering": "Unknown sort order."})
    if mine:
        if "project_management.tasks.view_own" not in permissions:
            raise PermissionDenied("You do not have permission to view your assigned tasks.")
        tasks = repositories.visible_tasks(company=company, membership=membership, view_own=True, view_project=False, view_all=False)
    else:
        tasks = _visible_tasks(company=company, membership=membership, permissions=permissions)
    if not any(
        permission in permissions for permission in (
            "project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all",
        )
    ):
        raise PermissionDenied("You do not have permission to view tasks.")
    filtered = repositories.filter_tasks(
        tasks, search=search, status=status, priority=priority, project_id=project_id,
        assignee_id=assignee_id if ("project_management.tasks.view_project" in permissions or "project_management.tasks.view_all" in permissions) else "",
        due_before=due_before, due_after=due_after,
    )
    today = company_today(company)
    window_end = upcoming_window_end(today)
    counts = {key: 0 for key, _label in Task.Status.choices}
    for row in repositories.task_status_counts(filtered):
        counts[row["status"]] = row["total"]
    totals = repositories.task_metric_totals(filtered, today=today, window_end=window_end)
    listed = repositories.filter_task_bucket(filtered, bucket, today=today, window_end=window_end)
    listed = repositories.order_tasks(listed, ordering)
    summary = {
        **monitoring.task_totals_payload(totals),
        "counts": counts,
        "total_non_cancelled": sum(v for k, v in counts.items() if k != Task.Status.CANCELLED),
        "today": today,
    }
    return listed, summary


def _visible_task(*, company, membership, actor, task_id):
    permissions = _permissions(actor, company)
    task = repositories.task_in_queryset(_visible_tasks(company=company, membership=membership, permissions=permissions), task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")
    return task, permissions


def _require_manager_scope(project, membership, permissions):
    if not _project_manageable(project, membership, permissions):
        raise NotFound("Project not found.")


def _eligible_assignee(*, project, company, membership_id):
    assignee = repositories.active_member_for_company(company=company, membership_id=membership_id)
    if assignee is None or not repositories.membership_is_project_member(project=project, membership_id=membership_id):
        raise ValidationError({"assignee_membership_id": "Choose an active company member on this project."})
    return assignee


def _validate_dates(data, existing=None):
    start = data.get("start_date", existing.start_date if existing else None)
    due = data.get("due_date", existing.due_date if existing else None)
    if start and due and due < start:
        raise ValidationError({"due_date": "Due date cannot be earlier than the start date."})


@transaction.atomic
def create_task(*, company, actor, membership, project_id, data):
    permissions = _permissions(actor, company)
    if "project_management.tasks.create" not in permissions:
        raise PermissionDenied("You do not have permission to create tasks.")
    if "project_management.tasks.assign" not in permissions:
        raise PermissionDenied("You do not have permission to assign tasks.")
    project = repositories.lock_project(company=company, project_id=project_id)
    if project is None:
        raise NotFound("Project not found.")
    _require_manager_scope(project, membership, permissions)
    if project.status != Project.Status.ACTIVE:
        raise ValidationError({"project": "Tasks can only be created in active projects."})
    values = dict(data)
    assignee = _eligible_assignee(project=project, company=company, membership_id=values.pop("assignee_membership_id"))
    policy_was_selected = "submission_policy_id" in values
    policy_id = values.pop("submission_policy_id", None)
    reviewer_id = values.pop("reviewer_membership_id", None)
    if policy_was_selected:
        _require(permissions, "project_management.policies.assign")
    from . import policies

    policy, snapshot = policies.effective_snapshot_for_new_task(
        company=company, project=project, task_policy_id=policy_id,
    )
    reviewer = None
    if reviewer_id is not None:
        _require(permissions, "project_management.policies.assign")
        reviewer = policies._active_reviewer(
            company=company, reviewer_id=reviewer_id,
            subject_id=assignee.pk, actor=actor, field="reviewer_membership_id",
        )
    elif policy and policy.review_required and policy.reviewer_rule == "project_manager" and project.manager_id != assignee.pk:
        reviewer = policies._active_reviewer(
            company=company, reviewer_id=project.manager_id,
            subject_id=assignee.pk, actor=actor, field="reviewer_membership_id",
        )
    elif policy and policy.review_required:
        raise ValidationError({"reviewer_membership_id": "Assign an eligible reviewer other than the task assignee."})
    _validate_dates(values)
    values["code"] = f"TSK-{uuid.uuid4().hex[:16].upper()}"
    task = repositories.create_task(
        project=project, actor=actor, actor_membership=membership,
        assignee=assignee, data=values, policy=policy,
        policy_snapshot=snapshot, reviewer=reviewer,
    )
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.task_assigned",
        target_type="task", target_id=task.pk,
        after_state={"policy_id": policy.pk if policy else None, "reviewer_id": reviewer.pk if reviewer else None, "snapshot": snapshot},
    )
    notify_after_commit(
        event_type="project_management.task.assigned", recipients=[assignee.user], company=company,
        title="New task assigned", body=f"{task.title} was assigned to you.",
        link=f"/projects/tasks/{task.pk}", actor=actor, dedupe_key=f"pm-assigned:{task.pk}",
    )
    return task


def get_task(*, company, membership, actor, task_id):
    return _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)[0]


@transaction.atomic
def update_task(*, company, membership, actor, task_id, data):
    task, permissions = _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    if "project_management.tasks.update" not in permissions:
        raise PermissionDenied("You do not have permission to edit tasks.")
    _require_manager_scope(task.project, membership, permissions)
    project = repositories.lock_project(company=company, project_id=task.project_id)
    if project is None or project.status not in (Project.Status.ACTIVE, Project.Status.ON_HOLD):
        raise ValidationError({"project": "Tasks cannot be edited in a closed or planned project."})
    task = repositories.lock_task(company=company, task_id=task_id)
    _validate_dates(data, task)
    for field, value in data.items():
        setattr(task, field, value)
    return repositories.save_task(task, fields=[*data.keys(), "updated_at"])


@transaction.atomic
def reassign_task(*, company, membership, actor, task_id, assignee_membership_id):
    task, permissions = _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    if "project_management.tasks.reassign" not in permissions:
        raise PermissionDenied("You do not have permission to assign tasks.")
    _require_manager_scope(task.project, membership, permissions)
    project = repositories.lock_project(company=company, project_id=task.project_id)
    if project is None or project.status not in (Project.Status.ACTIVE, Project.Status.ON_HOLD):
        raise ValidationError({"project": "Tasks cannot be reassigned in a closed project."})
    task = repositories.lock_task(company=company, task_id=task_id)
    assignee = _eligible_assignee(project=task.project, company=company, membership_id=assignee_membership_id)
    if repositories.task_has_submissions(task=task):
        raise ValidationError({"assignee_membership_id": "A task with a draft or submission cannot be reassigned."})
    if task.assignee_membership_id_snapshot == assignee.pk:
        return task
    previous = task.assignee
    updated = repositories.assignment_history(task=task, from_membership=previous, assignee=assignee, actor_membership=membership)
    link = f"/projects/tasks/{task.pk}"
    notify_after_commit(
        event_type="project_management.task.reassigned", recipients=[assignee.user], company=company,
        title="Task assigned to you", body=f"{task.title} was reassigned to you.",
        link=link, actor=actor,
    )
    if previous is not None and previous.pk != assignee.pk:
        notify_after_commit(
            event_type="project_management.task.reassigned", recipients=[previous.user], company=company,
            title="Task reassigned", body=f"{task.title} is no longer assigned to you.",
            link=link, actor=actor,
        )
    return updated


@transaction.atomic
def start_task(*, company, membership, actor, task_id):
    task, permissions = _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    if "project_management.tasks.update_own_status" not in permissions:
        raise PermissionDenied("You do not have permission to start tasks.")
    project = repositories.lock_project(company=company, project_id=task.project_id)
    task = repositories.lock_task(company=company, task_id=task_id)
    if task.assignee_membership_id_snapshot != membership.pk:
        raise NotFound("Task not found.")
    if project is None or project.status != Project.Status.ACTIVE or task.status != Task.Status.TODO:
        raise ValidationError({"status": "Only To Do tasks in active projects can be started."})
    task.status = Task.Status.IN_PROGRESS
    return repositories.save_task(task, fields=["status", "updated_at"])


@transaction.atomic
def cancel_task(*, company, membership, actor, task_id):
    task, permissions = _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    if "project_management.tasks.cancel" not in permissions:
        raise PermissionDenied("You do not have permission to cancel tasks.")
    _require_manager_scope(task.project, membership, permissions)
    project = repositories.lock_project(company=company, project_id=task.project_id)
    if project is None or project.status not in (Project.Status.ACTIVE, Project.Status.ON_HOLD):
        raise NotFound("Project not found.")
    task = repositories.lock_task(company=company, task_id=task_id)
    if task.status in (Task.Status.COMPLETED, Task.Status.CANCELLED):
        raise ValidationError({"status": "This task cannot be cancelled in its current status."})
    if task.status == Task.Status.IN_REVIEW:
        raise ValidationError({"status": "Resolve the pending review before cancelling this task."})
    task.status = Task.Status.CANCELLED
    task.completed_at = None
    return repositories.save_task(task, fields=["status", "completed_at", "updated_at"])


@transaction.atomic
def reopen_task(*, company, membership, actor, task_id):
    task, permissions = _visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    if "project_management.tasks.reopen" not in permissions:
        raise PermissionDenied("You do not have permission to reopen tasks.")
    _require_manager_scope(task.project, membership, permissions)
    project = repositories.lock_project(company=company, project_id=task.project_id)
    task = repositories.lock_task(company=company, task_id=task_id)
    if task.status != Task.Status.CANCELLED or project is None or project.status != Project.Status.ACTIVE:
        raise ValidationError({"status": "Only cancelled tasks in active projects can be reopened."})
    task.status = Task.Status.TODO
    return repositories.save_task(task, fields=["status", "updated_at"])


def project_task_summary(*, company, membership, actor, project_id):
    permissions = _permissions(actor, company)
    from .projects import get_project
    project = get_project(company=company, membership=membership, actor=actor, project_id=project_id)
    project_scope = "project_management.tasks.view_all" in permissions or (
        "project_management.tasks.view_project" in permissions and (
            project.manager_id == membership.pk or repositories.membership_is_project_member(project=project, membership_id=membership.pk)
        )
    )
    if project_scope:
        tasks = repositories.tasks_for_project(project=project)
        scope = "project"
    elif "project_management.tasks.view_own" in permissions:
        tasks = repositories.tasks_for_project_and_member(project=project, membership_id=membership.pk)
        scope = "own"
    else:
        raise PermissionDenied("You do not have permission to view tasks in this project.")
    counts = {key: 0 for key, _label in Task.Status.choices}
    for row in repositories.task_status_counts(tasks):
        counts[row["status"]] = row["total"]
    today = company_today(company)
    window_end = upcoming_window_end(today)
    metrics = monitoring.task_totals_payload(
        repositories.task_metric_totals(tasks, today=today, window_end=window_end),
    )
    total = metrics["total"]
    summary = {
        "scope": scope,
        "counts": counts,
        "total_non_cancelled": total,
        "progress_percent": metrics["progress_percent"],
        "metrics": metrics,
        "today": today,
        "upcoming_until": window_end,
    }
    return summary, tasks


@transaction.atomic
def change_project_status(*, company, membership, actor, project_id, new_status):
    permissions = _permissions(actor, company)
    if "project_management.projects.change_status" not in permissions:
        raise PermissionDenied("You do not have permission to change project status.")
    project = repositories.lock_project(company=company, project_id=project_id)
    if project is None:
        raise NotFound("Project not found.")
    _require_manager_scope(project, membership, permissions)
    allowed = {
        Project.Status.PLANNED: {Project.Status.ACTIVE},
        Project.Status.ACTIVE: {Project.Status.ON_HOLD},
        Project.Status.ON_HOLD: {Project.Status.ACTIVE},
    }
    if new_status not in allowed.get(project.status, set()):
        raise ValidationError({"status": "This project status transition is not available in Phase 2."})
    project.status = new_status
    return repositories.save_project(project)
