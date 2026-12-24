from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions, has_company_permission

from .. import repositories
from ..evidence import system_default_policy_snapshot
from ..models import Task, TaskSubmission
from . import policies
from . import tasks as task_service
from .locking import lock_task_chain, require_open_project
from .notify import notify_after_commit


MAX_FEEDBACK_LENGTH = 5000
APPROVED = "approved"
CHANGES_REQUESTED = "changes_requested"
REVIEW_PERMISSION = "project_management.submissions.review"


def _permissions(actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, codename):
    if codename not in permissions:
        raise PermissionDenied("You do not have permission to perform this action.")


def _reviewer_in_project(project, membership):
    return (
        project.manager_id == membership.pk
        or repositories.project_member(project=project, membership_id=membership.pk) is not None
    )


def _revalidate_reviewer(*, company, membership, project):
    """Check eligibility at decision time, not only when the reviewer was assigned."""
    active = repositories.active_member_for_company(company=company, membership_id=membership.pk)
    if active is None or not has_company_permission(user=membership.user, company=company, permission=REVIEW_PERMISSION):
        raise PermissionDenied("You are no longer eligible to review this submission.")
    if not _reviewer_in_project(project, membership):
        raise PermissionDenied("You are no longer a project member eligible to review this submission.")


def _task_participants(task):
    """Users involved in a task: assignee, reviewer and project manager."""
    members = [task.assignee, task.reviewer, task.project.manager]
    seen, users = set(), []
    for membership in members:
        if membership is None or membership.pk in seen:
            continue
        seen.add(membership.pk)
        users.append(membership.user)
    return users


@transaction.atomic
def decide_submission(*, company, actor, membership, submission_id, decision, feedback, version):
    permissions = _permissions(actor, company)
    _require(permissions, REVIEW_PERMISSION)
    probe = repositories.submission_for_company(company=company, submission_id=submission_id)
    if probe is None:
        raise NotFound("Submission not found.")
    project, task, submission = lock_task_chain(company=company, task_id=probe.task_id, submission_id=submission_id)
    require_open_project(project)

    if submission.reviewer_membership_id_snapshot != membership.pk:
        raise PermissionDenied("Only the assigned reviewer can decide this submission.")
    if membership.pk in (submission.submitter_membership_id_snapshot, submission.subject_membership_id_snapshot):
        raise PermissionDenied("You cannot review your own submission.")
    _revalidate_reviewer(company=company, membership=membership, project=project)

    if submission.status != TaskSubmission.Status.SUBMITTED or task.status != Task.Status.IN_REVIEW:
        raise ValidationError({"submission": "This submission is no longer awaiting review."})
    if repositories.review_for_submission(submission=submission) is not None:
        raise ValidationError({"submission": "This submission already has a review decision."})
    if version != submission.version or version != repositories.latest_submission_version(task=task):
        raise ValidationError({"version": "This submission has changed. Reload the review and try again."})

    feedback = (feedback or "").strip()
    if len(feedback) > MAX_FEEDBACK_LENGTH:
        raise ValidationError({"feedback": f"Use at most {MAX_FEEDBACK_LENGTH} characters."})
    if decision == CHANGES_REQUESTED and not feedback:
        raise ValidationError({"feedback": "Explain what must change before requesting changes."})
    if decision not in (APPROVED, CHANGES_REQUESTED):
        raise ValidationError({"decision": "Choose approved or changes requested."})
    review = repositories.create_review(
        submission=submission, decision=decision, feedback=feedback,
        reviewer=membership, reviewer_membership_id_snapshot=membership.pk,
    )
    now = timezone.now()
    if decision == APPROVED:
        task.status = Task.Status.COMPLETED
        task.completed_at = now
    else:
        task.status = Task.Status.IN_PROGRESS
        task.completed_at = None
    repositories.save_task(task, fields=["status", "completed_at", "updated_at"])
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type=f"submission.{decision}",
        target_type="task_submission", target_id=submission.pk,
        before_state={"task_status": Task.Status.IN_REVIEW, "submission_status": TaskSubmission.Status.SUBMITTED},
        after_state={"task_status": task.status, "version": submission.version, "review_id": review.pk, "decision": decision},
    )

    link = f"/projects/tasks/{task.pk}"
    subject = submission.subject.user if submission.subject else None
    if decision == APPROVED:
        notify_after_commit(
            event_type="project_management.submission.approved", recipients=[subject], company=company,
            title="Your work was approved", body=f"{task.title}: version {submission.version} was approved.",
            link=link, actor=actor, dedupe_key=f"pm-approved:{review.pk}",
        )
        notify_after_commit(
            event_type="project_management.task.completed", recipients=_task_participants(task), company=company,
            title="Task completed", body=f"{task.title} was completed.",
            link=link, actor=actor, dedupe_key=f"pm-completed:{task.pk}",
        )
    else:
        notify_after_commit(
            event_type="project_management.submission.changes_requested", recipients=[subject], company=company,
            title="Changes requested", body=f"{task.title}: a reviewer asked for changes.",
            link=link, actor=actor, dedupe_key=f"pm-changes:{review.pk}",
        )
    return review


def list_pending_reviews(*, company, actor, membership, search="", project_id=""):
    permissions = _permissions(actor, company)
    view_all = "project_management.submissions.view_all" in permissions
    view_project = "project_management.submissions.view_project" in permissions
    if not (view_all or view_project or REVIEW_PERMISSION in permissions):
        raise PermissionDenied("You do not have permission to review submissions.")
    queryset = repositories.review_queue_visible_to(
        repositories.review_queue_base(company=company),
        membership=membership, view_all=view_all, view_project=view_project,
    )
    if project_id:
        queryset = queryset.filter(task__project_id=project_id)
    if search:
        queryset = queryset.filter(
            Q(task__title__icontains=search)
            | Q(task__code__icontains=search)
            | Q(subject__user__first_name__icontains=search)
            | Q(subject__user__last_name__icontains=search)
            | Q(subject__user__email__icontains=search)
        )
    return queryset.order_by("submitted_at", "pk")


@transaction.atomic
def reassign_reviewer(*, company, actor, membership, task_id, reviewer_membership_id):
    permissions = _permissions(actor, company)
    if not ({"project_management.tasks.assign", "project_management.tasks.reassign"} & permissions):
        raise PermissionDenied("You do not have permission to assign reviewers.")
    probe, _ = task_service._visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    project, task, _ = lock_task_chain(company=company, task_id=probe.pk)
    task_service._require_manager_scope(project, membership, permissions)
    require_open_project(project)
    # Under the task lock no submission for this task can change state, so this
    # read is stable; the submission is then locked after the task (global order).
    pending = repositories.pending_submission_for_task(task=task)
    locked_pending = repositories.lock_submission(company=company, submission_id=pending.pk) if pending else None

    if task.status not in (Task.Status.TODO, Task.Status.IN_PROGRESS, Task.Status.IN_REVIEW):
        raise ValidationError({"task": "Reviewers can only change on open tasks."})
    snapshot = task.submission_policy_snapshot or system_default_policy_snapshot()
    if not snapshot.get("review_required"):
        raise ValidationError({"reviewer_membership_id": "This task does not require review."})

    reviewer = policies._active_reviewer(
        company=company, reviewer_id=reviewer_membership_id,
        subject_id=task.assignee_membership_id_snapshot, actor=actor, field="reviewer_membership_id",
    )
    if not _reviewer_in_project(project, reviewer):
        raise ValidationError({"reviewer_membership_id": "The reviewer must be the project manager or an active project member."})
    previous_id = task.reviewer_membership_id_snapshot
    if previous_id == reviewer.pk:
        return task

    previous = repositories.membership_in_company(company=company, membership_id=previous_id) if previous_id else None
    task.reviewer = reviewer
    task.reviewer_membership_id_snapshot = reviewer.pk
    repositories.save_task(task, fields=["reviewer", "reviewer_membership_id_snapshot", "updated_at"])
    if locked_pending is not None:
        locked_pending.reviewer = reviewer
        locked_pending.reviewer_membership_id_snapshot = reviewer.pk
        repositories.save_submission(locked_pending, fields=["reviewer", "reviewer_membership_id_snapshot", "updated_at"])

    audit = repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="reviewer.reassigned",
        target_type="task", target_id=task.pk,
        before_state={"reviewer_membership_id": previous_id},
        after_state={"reviewer_membership_id": reviewer.pk, "submission_id": locked_pending.pk if locked_pending else None},
    )
    link = f"/projects/tasks/{task.pk}"
    notify_after_commit(
        event_type="project_management.reviewer.reassigned", recipients=[reviewer.user], company=company,
        title="Review assigned", body=f"You are now the reviewer for {task.title}.",
        link=link, actor=actor, dedupe_key=f"pm-reviewer:{audit.pk}:new",
    )
    if previous is not None and previous.pk != reviewer.pk:
        notify_after_commit(
            event_type="project_management.reviewer.reassigned", recipients=[previous.user], company=company,
            title="Review removed", body=f"You are no longer the reviewer for {task.title}.",
            link=link, actor=actor, dedupe_key=f"pm-reviewer:{audit.pk}:previous",
        )
    return task
