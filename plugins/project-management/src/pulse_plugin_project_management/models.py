import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .storage import private_evidence_storage
from .evidence import evidence_upload_to, comment_attachment_upload_to


def default_policy_evidence_types():
    return ["description"]


class Project(models.Model):
    class Type(models.TextChoices):
        INTERNAL = "internal", "Internal project"
        CLIENT = "client", "Client project"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On hold"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        ARCHIVED = "archived", "Archived"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(
        "companies.Company", on_delete=models.CASCADE, related_name="pm_projects",
    )
    code = models.CharField(max_length=24)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    project_type = models.CharField(max_length=16, choices=Type.choices, default=Type.INTERNAL)
    client_reference = models.CharField(max_length=200, blank=True)
    manager = models.ForeignKey(
        "memberships.CompanyMembership", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="managed_projects",
    )
    default_submission_policy = models.ForeignKey(
        "TaskSubmissionPolicy", null=True, blank=True, on_delete=models.PROTECT,
        related_name="default_for_projects",
    )
    manager_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="created_pm_projects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pm_projects"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="pm_project_company_code_unique"),
            models.CheckConstraint(
                condition=(Q(project_type="internal") | ~Q(client_reference="")),
                name="pm_client_project_has_reference",
            ),
        ]
        indexes = [
            models.Index(fields=["company", "status"], name="pm_project_co_status_idx"),
            models.Index(fields=["company", "due_date"], name="pm_project_co_due_idx"),
        ]

    def __str__(self):
        return f"{self.code} — {self.name}"




class ProjectMember(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="members")
    membership = models.ForeignKey(
        "memberships.CompanyMembership", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="project_memberships",
    )
    membership_id_snapshot = models.BigIntegerField()
    joined_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="project_members_added",
    )

    class Meta:
        db_table = "pm_project_members"
        ordering = ["joined_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "membership"],
                condition=Q(membership__isnull=False),
                name="pm_project_active_membership_unique",
            ),
            models.UniqueConstraint(
                fields=["project", "membership_id_snapshot"],
                condition=Q(removed_at__isnull=True),
                name="pm_project_member_snapshot_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["project", "removed_at"], name="pm_member_project_active_idx"),
        ]

    @property
    def is_active(self):
        return self.removed_at is None and self.membership_id is not None


class Task(models.Model):
    class Status(models.TextChoices):
        TODO = "todo", "To Do"
        IN_PROGRESS = "in_progress", "In Progress"
        IN_REVIEW = "in_review", "In Review"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="tasks")
    code = models.CharField(max_length=24)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    assignee = models.ForeignKey(
        "memberships.CompanyMembership", null=True, on_delete=models.SET_NULL,
        related_name="assigned_pm_tasks",
    )
    assignee_membership_id_snapshot = models.BigIntegerField()
    assigned_by = models.ForeignKey(
        "memberships.CompanyMembership", null=True, on_delete=models.SET_NULL,
        related_name="assigned_pm_tasks_by",
    )
    assigned_by_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    submission_policy = models.ForeignKey(
        "TaskSubmissionPolicy", null=True, blank=True, on_delete=models.PROTECT,
        related_name="assigned_tasks",
    )
    submission_policy_snapshot = models.JSONField(default=dict, blank=True)
    reviewer = models.ForeignKey(
        "memberships.CompanyMembership", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="pm_tasks_to_review",
    )
    reviewer_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="created_pm_tasks",
    )
    priority = models.CharField(max_length=12, choices=Project.Priority.choices, default=Project.Priority.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.TODO, db_index=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pm_tasks"
        ordering = ["due_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["project", "code"], name="pm_task_project_code_unique"),
            models.CheckConstraint(condition=Q(due_date__isnull=True) | Q(start_date__isnull=True) | Q(due_date__gte=models.F("start_date")), name="pm_task_due_after_start"),
            models.CheckConstraint(condition=Q(status__in=["todo", "in_progress", "in_review", "completed", "cancelled"]), name="pm_task_status_valid"),
        ]
        indexes = [
            models.Index(fields=["project", "status"], name="pm_task_project_status_idx"),
            models.Index(fields=["assignee", "status"], name="pm_task_assignee_status_idx"),
            models.Index(fields=["project", "due_date"], name="pm_task_project_due_idx"),
            models.Index(fields=["assignee_membership_id_snapshot", "due_date"], name="pm_task_assignee_due_idx"),
        ]


class TaskAssignmentHistory(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="assignment_history")
    from_membership = models.ForeignKey(
        "memberships.CompanyMembership", null=True, on_delete=models.SET_NULL,
        related_name="pm_task_assignments_from",
    )
    from_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    to_membership = models.ForeignKey(
        "memberships.CompanyMembership", null=True, on_delete=models.SET_NULL,
        related_name="pm_task_assignments_to",
    )
    to_membership_id_snapshot = models.BigIntegerField()
    actor = models.ForeignKey(
        "memberships.CompanyMembership", null=True, on_delete=models.SET_NULL,
        related_name="pm_task_assignments_made",
    )
    actor_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_assignment_history"
        ordering = ["assigned_at", "pk"]


class TaskSubmissionPolicy(models.Model):
    class ReviewerRule(models.TextChoices):
        PROJECT_MANAGER = "project_manager", "Project manager"
        EXPLICIT = "explicitly_assigned", "Explicitly assigned reviewer"

    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="pm_submission_policies")
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True, db_index=True)
    is_company_default = models.BooleanField(default=False, db_index=True)
    allowed_evidence_types = models.JSONField(default=default_policy_evidence_types)
    required_evidence_types = models.JSONField(default=default_policy_evidence_types)
    requirement_groups = models.JSONField(default=list, blank=True)
    minimum_description_length = models.PositiveSmallIntegerField(default=20)
    maximum_attachment_count = models.PositiveSmallIntegerField(default=10)
    maximum_image_size_bytes = models.PositiveBigIntegerField(default=25 * 1024 * 1024)
    maximum_document_size_bytes = models.PositiveBigIntegerField(default=25 * 1024 * 1024)
    maximum_video_size_bytes = models.PositiveBigIntegerField(default=100 * 1024 * 1024)
    review_required = models.BooleanField(default=True)
    reviewer_rule = models.CharField(max_length=32, choices=ReviewerRule.choices, default=ReviewerRule.PROJECT_MANAGER)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="pm_policies_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pm_task_submission_policies"
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="pm_policy_company_name_unique"),
            models.UniqueConstraint(fields=["company"], condition=Q(is_active=True, is_company_default=True), name="pm_one_active_default_policy"),
        ]
        indexes = [models.Index(fields=["company", "is_active", "name"], name="pm_policy_company_active_idx")]


class TaskSubmission(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"

    task = models.ForeignKey(Task, on_delete=models.PROTECT, related_name="submissions")
    version = models.PositiveIntegerField()
    submitter = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_submissions_made")
    submitter_membership_id_snapshot = models.BigIntegerField()
    subject = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_submissions_owned")
    subject_membership_id_snapshot = models.BigIntegerField()
    policy = models.ForeignKey(TaskSubmissionPolicy, null=True, on_delete=models.PROTECT, related_name="submissions")
    policy_snapshot = models.JSONField(default=dict)
    reviewer = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_submissions_to_review")
    reviewer_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pm_task_submissions"
        ordering = ["task_id", "version"]
        constraints = [
            models.UniqueConstraint(fields=["task", "version"], name="pm_submission_task_version_unique"),
            models.UniqueConstraint(fields=["task"], condition=Q(status="draft"), name="pm_one_draft_per_task"),
            models.CheckConstraint(condition=(Q(status="draft", submitted_at__isnull=True) | Q(status="submitted", submitted_at__isnull=False)), name="pm_submission_status_timestamp_valid"),
        ]
        indexes = [
            models.Index(fields=["task", "status"], name="pm_submission_task_status_idx"),
            models.Index(fields=["status", "submitted_at"], name="pm_submission_status_time_idx"),
        ]


class TaskSubmissionAttachment(models.Model):
    class EvidenceType(models.TextChoices):
        IMAGE = "image", "Image"
        DOCUMENT = "document", "Document"
        VIDEO = "video", "Video"

    class ValidationStatus(models.TextChoices):
        VALID = "valid", "Validated"

    submission = models.ForeignKey(TaskSubmission, on_delete=models.PROTECT, related_name="attachments")
    evidence_type = models.CharField(max_length=16, choices=EvidenceType.choices)
    file = models.FileField(storage=private_evidence_storage, upload_to=evidence_upload_to)
    original_filename = models.CharField(max_length=255)
    validated_content_type = models.CharField(max_length=120)
    file_size = models.PositiveBigIntegerField()
    uploading_membership = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_evidence_uploaded")
    uploading_membership_id_snapshot = models.BigIntegerField()
    validation_status = models.CharField(max_length=12, choices=ValidationStatus.choices, default=ValidationStatus.VALID)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_submission_attachments"
        ordering = ["created_at", "pk"]
        indexes = [
            models.Index(fields=["submission", "evidence_type"], name="pm_attach_submission_type_idx"),
        ]


class TaskSubmissionLink(models.Model):
    submission = models.ForeignKey(TaskSubmission, on_delete=models.PROTECT, related_name="links")
    url = models.URLField(max_length=2048)
    created_by = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_submission_links_created")
    created_by_membership_id_snapshot = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_submission_links"
        ordering = ["created_at", "pk"]


class TaskSubmissionReview(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        CHANGES_REQUESTED = "changes_requested", "Changes requested"

    submission = models.OneToOneField(TaskSubmission, on_delete=models.PROTECT, related_name="review")
    decision = models.CharField(max_length=20, choices=Decision.choices)
    feedback = models.TextField(blank=True)
    reviewer = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_reviews_made")
    reviewer_membership_id_snapshot = models.BigIntegerField()
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_submission_reviews"
        ordering = ["-decided_at", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(decision="approved") | ~Q(feedback=""), name="pm_review_changes_feedback_required")]


class TaskComment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.PROTECT, related_name="comments")
    author = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_task_comments")
    author_membership_id_snapshot = models.BigIntegerField()
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "pm_task_comments"
        ordering = ["created_at", "pk"]
        indexes = [models.Index(fields=["task", "created_at"], name="pm_comment_task_created_idx")]


class TaskCommentAttachment(models.Model):
    comment = models.ForeignKey(TaskComment, on_delete=models.PROTECT, related_name="attachments")
    evidence_type = models.CharField(max_length=16, choices=TaskSubmissionAttachment.EvidenceType.choices)
    file = models.FileField(storage=private_evidence_storage, upload_to=comment_attachment_upload_to)
    original_filename = models.CharField(max_length=255)
    validated_content_type = models.CharField(max_length=120)
    file_size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_comment_attachments"
        ordering = ["created_at", "pk"]


class ProjectManagementAuditEvent(models.Model):
    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="pm_audit_events")
    actor = models.ForeignKey("memberships.CompanyMembership", null=True, on_delete=models.SET_NULL, related_name="pm_audit_events")
    actor_membership_id_snapshot = models.BigIntegerField(null=True, blank=True)
    event_type = models.CharField(max_length=80, db_index=True)
    target_type = models.CharField(max_length=60)
    target_id = models.CharField(max_length=64)
    before_state = models.JSONField(default=dict, blank=True)
    after_state = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_audit_events"
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["company", "created_at"], name="pm_audit_company_created_idx")]


class TaskDeadlineReminder(models.Model):
    """Ledger of deadline reminders sent for a task.

    One row per task, kind, period and recipient. The unique constraint makes
    reminders exactly-once across retries, overlapping scheduler runs and
    repeated runs, and it holds even when the recipient's in-app preference
    suppresses the notification row itself.
    """

    class Kind(models.TextChoices):
        DUE_SOON = "due_soon", "Due soon"
        OVERDUE = "overdue", "Overdue"

    task = models.ForeignKey(Task, on_delete=models.PROTECT, related_name="deadline_reminders")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    # Due date for due-soon reminders, company-local day for overdue reminders.
    period_date = models.DateField()
    recipient_membership_id_snapshot = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pm_task_deadline_reminders"
        constraints = [
            models.UniqueConstraint(
                fields=["task", "kind", "period_date", "recipient_membership_id_snapshot"],
                name="pm_deadline_reminder_unique",
            ),
        ]
