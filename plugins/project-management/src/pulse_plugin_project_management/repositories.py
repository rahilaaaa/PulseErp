from django.db.models import Case, Count, Exists, F, IntegerField, OuterRef, Q, Value, When

from apps.memberships.models import CompanyMembership

from .models import (
    Project, ProjectManagementAuditEvent, ProjectMember, Task,
    TaskAssignmentHistory, TaskComment, TaskCommentAttachment, TaskSubmission, TaskSubmissionAttachment,
    TaskSubmissionLink, TaskSubmissionPolicy, TaskSubmissionReview,
)


def projects_for_company(*, company):
    return Project.objects.filter(company=company).select_related(
        "manager__user", "created_by",
    ).prefetch_related("members__membership__user")


def project_for_company(*, company, project_id):
    return projects_for_company(company=company).select_related("default_submission_policy").filter(pk=project_id).first()


def policy_name_exists(*, company, name, exclude_id=None):
    qs = TaskSubmissionPolicy.objects.filter(company=company, name__iexact=name)
    if exclude_id is not None:
        qs = qs.exclude(pk=exclude_id)
    return qs.exists()


def create_policy(**values):
    return TaskSubmissionPolicy.objects.create(**values)


def policies_for_company(*, company, include_inactive=True):
    qs = TaskSubmissionPolicy.objects.filter(company=company).select_related("created_by")
    return qs if include_inactive else qs.filter(is_active=True)


def policy_for_company(*, company, policy_id):
    return TaskSubmissionPolicy.objects.filter(company=company, pk=policy_id).first()


def lock_policy(*, company, policy_id):
    return TaskSubmissionPolicy.objects.select_for_update().filter(company=company, pk=policy_id).first()


def active_company_default_policy(*, company, lock=False):
    qs = TaskSubmissionPolicy.objects.filter(company=company, is_active=True, is_company_default=True)
    return (qs.select_for_update() if lock else qs).first()


def save_policy(policy, *, fields=None):
    policy.save(update_fields=fields)
    return policy


def clear_company_default_policies(*, company, except_id=None):
    qs = TaskSubmissionPolicy.objects.filter(company=company, is_company_default=True)
    if except_id is not None:
        qs = qs.exclude(pk=except_id)
    return qs.update(is_company_default=False)


def create_audit_event(*, company, actor_membership, event_type, target_type, target_id, before_state=None, after_state=None):
    return ProjectManagementAuditEvent.objects.create(
        company=company, actor=actor_membership,
        actor_membership_id_snapshot=actor_membership.pk if actor_membership else None,
        event_type=event_type, target_type=target_type, target_id=str(target_id),
        before_state=before_state or {}, after_state=after_state or {},
    )


def task_has_submissions(*, task):
    return TaskSubmission.objects.filter(task=task).exists()


def lock_submission(*, company, submission_id):
    return TaskSubmission.objects.select_for_update(of=("self",)).select_related(
        "task__project", "subject", "submitter", "policy", "reviewer",
    ).filter(task__project__company=company, pk=submission_id).first()


def submission_for_company(*, company, submission_id, lock=False):
    qs = TaskSubmission.objects.filter(
        task__project__company=company, pk=submission_id,
    ).select_related("task__project__manager__user", "subject", "submitter", "policy", "reviewer").prefetch_related("attachments", "links")
    return (qs.select_for_update(of=("self",)) if lock else qs).first()


def submission_for_attachment(*, company, attachment_id):
    attachment = submission_attachment(company=company, attachment_id=attachment_id)
    return submission_for_company(company=company, submission_id=attachment.submission_id) if attachment else None


def submissions_for_task(*, task):
    return TaskSubmission.objects.filter(task=task).select_related("submitter__user", "subject__user", "reviewer__user", "policy")


def workspace_versions(task, membership, *, full, own, reviewer):
    rows = submissions_for_task(task=task).select_related("review__reviewer__user")
    if full:
        return rows
    scope = Q(pk__in=[])
    if own:
        scope |= Q(subject_membership_id_snapshot=membership.pk)
    if reviewer:
        scope |= Q(reviewer_membership_id_snapshot=membership.pk)
    return rows.filter(scope)


def workspace_candidates(task, *, reviewer):
    from apps.authorization.models import Permission
    from apps.memberships.models import MembershipRole

    project = task.project
    members = active_project_members(project=project).values("membership_id")
    candidates = CompanyMembership.objects.filter(
        company=project.company_id, status=CompanyMembership.Status.ACTIVE, user__is_active=True,
    ).select_related("user")
    if not reviewer:
        return candidates.filter(pk__in=members)
    # Match get_company_permissions for a whole page without one lookup per candidate.
    permission = Permission.objects.filter(is_active=True, codename="project_management.submissions.review")
    grants = MembershipRole.objects.filter(
        role__company_id=project.company_id, role__role_permissions__permission__in=permission,
    ).values("membership_id")
    return candidates.filter(
        Q(pk__in=members) | Q(pk=project.manager_id),
    ).filter(Q(pk__in=grants) | (Q(role=CompanyMembership.Role.OWNER) & Q(Exists(permission))))


def workspace_audit(task, versions, *, include_task):
    from django.db.models import CharField
    from django.db.models.functions import Cast

    ids = versions.order_by().values(target=Cast("pk", CharField()))
    targets = Q(target_type="task_submission", target_id__in=ids)
    if include_task:
        targets |= Q(target_type="task", target_id=str(task.pk))
    return ProjectManagementAuditEvent.objects.filter(
        targets, company_id=task.project.company_id,
    ).select_related("actor__user")


def active_draft_for_task(*, task, lock=False):
    qs = TaskSubmission.objects.filter(task=task, status=TaskSubmission.Status.DRAFT)
    return (qs.select_for_update() if lock else qs).first()


def latest_submission_version(*, task):
    return TaskSubmission.objects.filter(task=task).order_by("-version").values_list("version", flat=True).first() or 0


def create_submission(**values):
    return TaskSubmission.objects.create(**values)


def save_submission(submission, *, fields=None):
    submission.save(update_fields=fields)
    return submission


def submission_attachment(*, company, attachment_id):
    return TaskSubmissionAttachment.objects.filter(
        pk=attachment_id, submission__task__project__company=company,
    ).select_related("submission__task__project", "submission__subject", "uploading_membership").first()


def attachments_for_submission(*, submission):
    return TaskSubmissionAttachment.objects.filter(submission=submission)


def attachment_count(*, submission):
    return TaskSubmissionAttachment.objects.filter(submission=submission).count()


def attachment_total_bytes(*, submission):
    from django.db.models import Sum

    return TaskSubmissionAttachment.objects.filter(submission=submission).aggregate(total=Sum("file_size"))["total"] or 0


def evidence_types_for_submission(*, submission):
    return set(TaskSubmissionAttachment.objects.filter(submission=submission).values_list("evidence_type", flat=True))


def create_attachment(**values):
    return TaskSubmissionAttachment.objects.create(**values)


def save_attachment(attachment):
    attachment.save(force_insert=True)
    return attachment


def delete_attachment(attachment):
    return attachment.delete()


def submission_link(*, company, link_id):
    return TaskSubmissionLink.objects.filter(
        pk=link_id, submission__task__project__company=company,
    ).select_related("submission__task__project", "submission__subject").first()


def links_for_submission(*, submission):
    return TaskSubmissionLink.objects.filter(submission=submission)


def link_count(*, submission):
    return TaskSubmissionLink.objects.filter(submission=submission).count()


def create_submission_link(**values):
    return TaskSubmissionLink.objects.create(**values)


def delete_submission_link(link):
    return link.delete()


def visible_projects(*, company, membership, view_all, search="", status="", project_type=""):
    projects = projects_for_company(company=company)
    if search:
        projects = projects.filter(name__icontains=search.strip())
    if status:
        projects = projects.filter(status=status)
    if project_type:
        projects = projects.filter(project_type=project_type)
    if view_all:
        return projects
    return projects.filter(
        Q(manager=membership)
        | Q(members__membership=membership, members__removed_at__isnull=True)
    ).distinct()


def memberships_for_company(*, company, membership_ids, active_only=True):
    qs = CompanyMembership.objects.filter(company=company, pk__in=membership_ids)
    if active_only:
        qs = qs.filter(status=CompanyMembership.Status.ACTIVE, user__is_active=True)
    return qs.select_related("user")


def eligible_project_memberships(*, company, project=None):
    qs = CompanyMembership.objects.filter(
        company=company, status=CompanyMembership.Status.ACTIVE, user__is_active=True,
    )
    if project is not None:
        active_ids = ProjectMember.objects.filter(
            project=project, removed_at__isnull=True, membership__isnull=False,
        ).values("membership_id")
        qs = qs.exclude(pk__in=active_ids)
    return qs.select_related("user").order_by("user__first_name", "user__last_name", "pk")


def active_project_members(*, project):
    return ProjectMember.objects.filter(
        project=project, removed_at__isnull=True, membership__isnull=False,
    ).select_related("membership__user", "added_by")


def project_member(*, project, membership_id):
    return ProjectMember.objects.filter(
        project=project, membership_id=membership_id, removed_at__isnull=True,
    ).select_related("membership__user").first()


def lock_project(*, company, project_id):
    return Project.objects.select_for_update(of=("self",)).select_related("manager", "default_submission_policy").filter(
        company=company, pk=project_id,
    ).first()


def create_project(*, company, actor, data):
    return Project.objects.create(company=company, created_by=actor, **data)


def save_project(project):
    project.save()
    return project


def add_project_member(*, project, membership, actor):
    return ProjectMember.objects.create(
        project=project, membership=membership,
        membership_id_snapshot=membership.pk, added_by=actor,
    )


def project_member_by_id(*, project, membership_id):
    return ProjectMember.objects.filter(
        project=project, membership_id=membership_id,
    ).first()


def reactivate_project_member(*, row, membership, actor):
    from django.utils import timezone

    row.membership = membership
    row.removed_at = None
    row.joined_at = timezone.now()
    row.added_by = actor
    row.save(update_fields=["membership", "removed_at", "joined_at", "added_by"])
    return row


def remove_project_member(*, row, removed_at):
    row.removed_at = removed_at
    row.save(update_fields=["removed_at"])
    return row


def active_membership_for_user(*, company, user):
    return CompanyMembership.objects.filter(
        company=company, user=user, status=CompanyMembership.Status.ACTIVE,
    ).first()


def project_status_counts(projects):
    return projects.values("status").annotate(total=Count("pk"))


def task_queryset(*, company):
    return Task.objects.filter(project__company=company).select_related(
        "project", "project__manager__user", "assignee__user", "assigned_by__user", "created_by",
        "submission_policy", "reviewer__user",
    )


def tasks_for_project(*, project):
    return Task.objects.filter(project=project).select_related(
        "project", "assignee__user", "assigned_by__user", "created_by",
    )


def membership_is_project_member(*, project, membership_id):
    return ProjectMember.objects.filter(
        project=project, membership_id=membership_id, removed_at__isnull=True,
        membership__isnull=False,
    ).exists()


def active_member_for_company(*, company, membership_id):
    return CompanyMembership.objects.filter(
        company=company, pk=membership_id, status=CompanyMembership.Status.ACTIVE,
        user__is_active=True,
    ).select_related("user").first()


def create_task(*, project, actor, actor_membership, assignee, data, policy=None, policy_snapshot=None, reviewer=None):
    task = Task.objects.create(
        project=project, created_by=actor, assignee=assignee,
        assignee_membership_id_snapshot=assignee.pk,
        assigned_by=actor_membership,
        assigned_by_membership_id_snapshot=actor_membership.pk,
        submission_policy=policy,
        submission_policy_snapshot=policy_snapshot or {},
        reviewer=reviewer,
        reviewer_membership_id_snapshot=reviewer.pk if reviewer else None,
        **data,
    )
    TaskAssignmentHistory.objects.create(
        task=task, to_membership=assignee, to_membership_id_snapshot=assignee.pk,
        actor=actor_membership, actor_membership_id_snapshot=actor_membership.pk,
    )
    return task


def lock_task(*, company, task_id):
    return task_queryset(company=company).select_for_update(of=("self",)).filter(pk=task_id).first()


def task_for_company(*, company, task_id):
    return task_queryset(company=company).filter(pk=task_id).first()


def assignment_history(*, task, from_membership, assignee, actor_membership):
    TaskAssignmentHistory.objects.create(
        task=task, from_membership=from_membership,
        from_membership_id_snapshot=task.assignee_membership_id_snapshot,
        to_membership=assignee, to_membership_id_snapshot=assignee.pk,
        actor=actor_membership, actor_membership_id_snapshot=actor_membership.pk,
    )
    task.assignee = assignee
    task.assignee_membership_id_snapshot = assignee.pk
    task.assigned_by = actor_membership
    task.assigned_by_membership_id_snapshot = actor_membership.pk
    task.save(update_fields=["assignee", "assignee_membership_id_snapshot", "assigned_by", "assigned_by_membership_id_snapshot", "updated_at"])
    return task


def save_task(task, *, fields=None):
    task.save(update_fields=fields)
    return task


def unfinished_tasks_for_member(*, project, membership_id):
    return Task.objects.filter(
        project=project, assignee_membership_id_snapshot=membership_id,
    ).exclude(status__in=[Task.Status.COMPLETED, Task.Status.CANCELLED])


def task_status_counts(tasks):
    return tasks.values("status").annotate(total=Count("pk"))


def visible_tasks(*, company, membership, view_own, view_project, view_all):
    from django.db.models import Q

    tasks = task_queryset(company=company)
    if view_all:
        return tasks
    visible = tasks.none()
    if view_own:
        visible = visible | tasks.filter(assignee_membership_id_snapshot=membership.pk)
    if view_project:
        visible = visible | tasks.filter(
            Q(project__manager=membership)
            | Q(project__members__membership=membership, project__members__removed_at__isnull=True)
        )
    return visible.distinct()


def filter_tasks(tasks, *, search="", status="", priority="", project_id="", assignee_id="", due_before="", due_after=""):
    from django.db.models import Q

    if search:
        search = search.strip()
        tasks = tasks.filter(Q(title__icontains=search) | Q(code__icontains=search) | Q(project__name__icontains=search))
    if status:
        tasks = tasks.filter(status=status)
    if priority:
        tasks = tasks.filter(priority=priority)
    if project_id:
        tasks = tasks.filter(project_id=project_id)
    if assignee_id:
        tasks = tasks.filter(assignee_membership_id_snapshot=assignee_id)
    if due_before:
        tasks = tasks.filter(due_date__lte=due_before)
    if due_after:
        tasks = tasks.filter(due_date__gte=due_after)
    return tasks.distinct()


def task_in_queryset(tasks, *, task_id):
    return tasks.filter(pk=task_id).first()


def tasks_for_project_and_member(*, project, membership_id):
    return tasks_for_project(project=project).filter(assignee_membership_id_snapshot=membership_id)


def overdue_task_count(tasks, *, before_date):
    return tasks.filter(due_date__lt=before_date).exclude(
        status__in=[Task.Status.COMPLETED, Task.Status.CANCELLED],
    ).count()


def has_unfinished_tasks_for_member(*, project, membership_id):
    return unfinished_tasks_for_member(project=project, membership_id=membership_id).exists()


# Task reviews and collaboration


def review_queue_base(*, company):
    return TaskSubmission.objects.filter(
        task__project__company=company,
        status=TaskSubmission.Status.SUBMITTED,
        review__isnull=True,
    ).select_related("task__project", "subject__user", "reviewer__user")


def review_queue_visible_to(queryset, *, membership, view_all, view_project):
    if view_all:
        return queryset
    scope = Q(reviewer_membership_id_snapshot=membership.pk)
    if view_project:
        scope |= Q(task__project__manager_id=membership.pk)
        scope |= Q(
            task__project__members__membership_id=membership.pk,
            task__project__members__removed_at__isnull=True,
        )
    return queryset.filter(scope).distinct()


def my_submissions(*, company, membership):
    """Submitted versions of the member's own work."""
    return TaskSubmission.objects.filter(
        task__project__company=company, status=TaskSubmission.Status.SUBMITTED,
        subject_membership_id_snapshot=membership.pk,
    ).select_related("task__project", "review").order_by("-submitted_at", "-pk")


def pending_submission_for_task(*, task):
    return TaskSubmission.objects.filter(
        task=task, status=TaskSubmission.Status.SUBMITTED, review__isnull=True,
    ).first()


def submission_ids_for_task(*, task):
    return list(TaskSubmission.objects.filter(task=task).values_list("pk", flat=True))


def review_for_submission(*, submission):
    return TaskSubmissionReview.objects.filter(submission=submission).first()


def create_review(**values):
    return TaskSubmissionReview.objects.create(**values)


def membership_in_company(*, company, membership_id):
    return CompanyMembership.objects.select_related("user").filter(company=company, pk=membership_id).first()


def memberships_in_company(*, company, ids):
    return CompanyMembership.objects.select_related("user").filter(company=company, pk__in=ids)


def comments_for_task(*, task):
    return TaskComment.objects.filter(task=task).select_related("author__user").order_by("created_at", "pk")


def comments_with_files(rows, has_files):
    files = Exists(TaskCommentAttachment.objects.filter(comment=OuterRef("pk")))
    return rows.filter(files if has_files else ~files)


def create_comment(**values):
    return TaskComment.objects.create(**values)


def assignments_for_task(*, task):
    return TaskAssignmentHistory.objects.filter(task=task).select_related("to_membership__user", "actor__user")


def audit_events_for_task(*, company, task, submission_ids):
    targets = Q(target_type="task", target_id=str(task.pk))
    if submission_ids:
        targets |= Q(target_type="task_submission", target_id__in=[str(pk) for pk in submission_ids])
    return ProjectManagementAuditEvent.objects.filter(company=company).filter(targets).select_related("actor__user")


# Monitoring: overview, progress, calendar, workload and reports.
#
# Status buckets partition the work so counts never overlap:
#   todo | in_progress (no changes requested) | in_review |
#   changes_requested (in progress after a review) | completed | cancelled.
# Overdue and upcoming are date overlays on open tasks, not statuses.

OPEN_TASK_STATUSES = (Task.Status.TODO, Task.Status.IN_PROGRESS, Task.Status.IN_REVIEW)
TASK_BUCKETS = (
    "all", "todo", "in_progress", "in_review", "changes_requested",
    "completed", "overdue", "upcoming", "open",
)


TASK_ORDERINGS = (
    "due_date", "-due_date", "priority", "-priority", "title", "status", "-created_at",
)
_PRIORITY_RANK = Case(
    When(priority="urgent", then=Value(0)),
    When(priority="high", then=Value(1)),
    When(priority="medium", then=Value(2)),
    When(priority="low", then=Value(3)),
    default=Value(4),
    output_field=IntegerField(),
)


def order_tasks(tasks, ordering):
    """Whitelisted sorts only. Undated tasks always sort last for date order."""
    if ordering == "due_date":
        return tasks.order_by(F("due_date").asc(nulls_last=True), "code", "pk")
    if ordering == "-due_date":
        return tasks.order_by(F("due_date").desc(nulls_last=True), "code", "pk")
    if ordering == "priority":
        return tasks.annotate(priority_rank=_PRIORITY_RANK).order_by("priority_rank", "due_date", "pk")
    if ordering == "-priority":
        return tasks.annotate(priority_rank=_PRIORITY_RANK).order_by("-priority_rank", "due_date", "pk")
    if ordering == "title":
        return tasks.order_by("title", "pk")
    if ordering == "status":
        return tasks.order_by("status", F("due_date").asc(nulls_last=True), "pk")
    if ordering == "-created_at":
        return tasks.order_by("-created_at", "pk")
    raise ValueError(f"Unknown task ordering: {ordering}")


def changes_requested_exists():
    """A reviewer requested changes on this task at some point.

    An in-progress task reaches that state only from To Do or from a
    changes-requested review (an approval completes the task), so this
    identifies tasks requiring changes without a separate status.
    """
    return Exists(TaskSubmissionReview.objects.filter(
        submission__task=OuterRef("pk"),
        decision=TaskSubmissionReview.Decision.CHANGES_REQUESTED,
    ))


def filter_task_bucket(tasks, bucket, *, today, window_end):
    if bucket in ("", "all"):
        return tasks
    if bucket == "todo":
        return tasks.filter(status=Task.Status.TODO)
    if bucket == "in_progress":
        return tasks.filter(status=Task.Status.IN_PROGRESS).exclude(changes_requested_exists())
    if bucket == "in_review":
        return tasks.filter(status=Task.Status.IN_REVIEW)
    if bucket == "changes_requested":
        return tasks.filter(status=Task.Status.IN_PROGRESS).filter(changes_requested_exists())
    if bucket == "completed":
        return tasks.filter(status=Task.Status.COMPLETED)
    if bucket == "overdue":
        return tasks.filter(status__in=OPEN_TASK_STATUSES, due_date__lt=today)
    if bucket == "upcoming":
        return tasks.filter(status__in=OPEN_TASK_STATUSES, due_date__gte=today, due_date__lte=window_end)
    if bucket == "open":
        return tasks.filter(status__in=OPEN_TASK_STATUSES)
    raise ValueError(f"Unknown task bucket: {bucket}")


def task_metric_aggregates(*, today, window_end):
    open_tasks = Q(status__in=OPEN_TASK_STATUSES)
    changes = changes_requested_exists()

    def status_count(status):
        return Count("pk", filter=Q(status=status), distinct=True)

    return {
        "todo": status_count(Task.Status.TODO),
        "in_progress": Count("pk", filter=Q(status=Task.Status.IN_PROGRESS) & ~changes, distinct=True),
        "in_review": status_count(Task.Status.IN_REVIEW),
        "changes_requested": Count("pk", filter=Q(status=Task.Status.IN_PROGRESS) & changes, distinct=True),
        "completed": status_count(Task.Status.COMPLETED),
        "cancelled": status_count(Task.Status.CANCELLED),
        "open": Count("pk", filter=open_tasks, distinct=True),
        "overdue": Count("pk", filter=open_tasks & Q(due_date__lt=today), distinct=True),
        "upcoming": Count("pk", filter=open_tasks & Q(due_date__gte=today, due_date__lte=window_end), distinct=True),
    }


def _plain_tasks(tasks):
    """Aggregate over a plain task table, not a DISTINCT visibility query.

    Aggregating a distinct queryset wraps it in a subquery, which hides the
    outer pm_tasks alias that the review Exists() refers to.
    """
    return Task.objects.filter(pk__in=tasks.order_by().values("pk"))


def task_metric_totals(tasks, *, today, window_end):
    return _plain_tasks(tasks).aggregate(**task_metric_aggregates(today=today, window_end=window_end))


def task_metric_totals_by(tasks, field, *, keys, today, window_end):
    """One grouped query for many groups (projects, assignees): no per-row queries."""
    rows = _plain_tasks(tasks).filter(**{f"{field}__in": keys}).order_by().values(field).annotate(
        **task_metric_aggregates(today=today, window_end=window_end),
    )
    return {row[field]: row for row in rows}


def project_visible_task_ids(tasks):
    return tasks.order_by().values("pk")


def assignee_ids_for_tasks(tasks):
    return tasks.order_by().values("assignee_membership_id_snapshot")


def active_project_member_ids(*, projects):
    return ProjectMember.objects.filter(
        project__in=projects.order_by().values("pk"), removed_at__isnull=True, membership__isnull=False,
    ).order_by().values("membership_id")


def project_counts_by_member(*, projects, membership_ids):
    rows = ProjectMember.objects.filter(
        project__in=projects.order_by().values("pk"), removed_at__isnull=True,
        membership_id__in=membership_ids, membership__isnull=False,
    ).order_by().values("membership_id").annotate(total=Count("project", distinct=True))
    return {row["membership_id"]: row["total"] for row in rows}


def workload_memberships(*, company, tasks, projects):
    """Active company members who hold visible tasks or sit on visible projects."""
    return CompanyMembership.objects.filter(
        company=company, status=CompanyMembership.Status.ACTIVE, user__is_active=True,
    ).filter(
        Q(pk__in=assignee_ids_for_tasks(tasks)) | Q(pk__in=active_project_member_ids(projects=projects)),
    ).select_related("user").order_by("user__first_name", "user__last_name", "pk")


def calendar_tasks(tasks, *, start, end):
    return tasks.filter(due_date__gte=start, due_date__lte=end).order_by("due_date", "code")


def calendar_projects(projects, *, start, end):
    return projects.filter(due_date__gte=start, due_date__lte=end).order_by("due_date", "code")


def submission_review_totals(submissions):
    return submissions.order_by().aggregate(
        draft=Count("pk", filter=Q(status=TaskSubmission.Status.DRAFT), distinct=True),
        awaiting_review=Count("pk", filter=Q(status=TaskSubmission.Status.SUBMITTED, review__isnull=True), distinct=True),
        approved=Count("pk", filter=Q(review__decision=TaskSubmissionReview.Decision.APPROVED), distinct=True),
        changes_requested=Count("pk", filter=Q(review__decision=TaskSubmissionReview.Decision.CHANGES_REQUESTED), distinct=True),
    )


def completion_blockers(*, project):
    tasks = Task.objects.filter(project=project)
    unfinished = tasks.exclude(status__in=[Task.Status.COMPLETED, Task.Status.CANCELLED]).count()
    awaiting = TaskSubmission.objects.filter(
        task__project=project, status=TaskSubmission.Status.SUBMITTED, review__isnull=True,
    ).count()
    return {"unfinished_tasks": unfinished, "awaiting_review": awaiting}
