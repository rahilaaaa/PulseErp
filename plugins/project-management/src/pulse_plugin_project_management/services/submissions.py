import logging

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import Storage
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions, has_company_permission
from .. import repositories
from ..evidence import safe_original_filename, system_default_policy_snapshot, validate_evidence_file
from ..models import ProjectManagementAuditEvent, Task, TaskSubmission, TaskSubmissionAttachment, TaskSubmissionLink
from . import policies
from .locking import lock_task_chain, require_open_project
from .notify import notify_after_commit


logger = logging.getLogger(__name__)


def _permissions(actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, codename):
    if codename not in permissions:
        raise PermissionDenied("You do not have permission to perform this action.")


def _project_scope(task, membership, permissions):
    return (
        task.project.manager_id == membership.pk
        or repositories.project_member(project=task.project, membership_id=membership.pk) is not None
        or "project_management.projects.manage_all" in permissions
    )


def _can_view_submission(*, submission, membership, permissions):
    if "project_management.submissions.view_all" in permissions:
        return True
    if submission.reviewer_membership_id_snapshot == membership.pk and "project_management.submissions.review" in permissions:
        return True
    if "project_management.submissions.view_project" in permissions and _project_scope(submission.task, membership, permissions):
        return True
    return "project_management.submissions.view_own" in permissions and submission.subject_membership_id_snapshot == membership.pk


def _get_scoped_submission(*, company, actor, membership, submission_id, for_edit=False):
    submission = repositories.submission_for_company(company=company, submission_id=submission_id, lock=for_edit)
    if submission is None:
        raise NotFound("Submission not found.")
    permissions = _permissions(actor, company)
    if for_edit:
        if submission.status != TaskSubmission.Status.DRAFT:
            raise ValidationError({"submission": "Submitted work is immutable."})
        if membership.pk in (submission.submitter_membership_id_snapshot, submission.subject_membership_id_snapshot):
            if membership.pk == submission.submitter_membership_id_snapshot or submission.subject_membership_id_snapshot == membership.pk:
                return submission, permissions
        if "project_management.submissions.submit_on_behalf" in permissions and _project_scope(submission.task, membership, permissions):
            return submission, permissions
        raise PermissionDenied("Only the submitter or an authorized project manager may edit this draft.")
    if not _can_view_submission(submission=submission, membership=membership, permissions=permissions):
        raise NotFound("Submission not found.")
    return submission, permissions


def _submission_task(*, company, task_id, actor, membership, for_create=False):
    task = repositories.lock_task(company=company, task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")
    permissions = _permissions(actor, company)
    if for_create:
        if task.assignee_membership_id_snapshot != membership.pk:
            if "project_management.submissions.submit_on_behalf" not in permissions or not _project_scope(task, membership, permissions):
                raise NotFound("Task not found.")
        else:
            _require(permissions, "project_management.submissions.create")
        if task.status != Task.Status.IN_PROGRESS:
            raise ValidationError({"task": "Start the task before preparing a submission."})
    return task, permissions


def _can_edit_draft(*, submission, actor, membership, company, permissions):
    if submission.status != TaskSubmission.Status.DRAFT:
        raise ValidationError({"submission": "Submitted work is immutable."})
    if membership.pk in (submission.submitter_membership_id_snapshot, submission.subject_membership_id_snapshot):
        return
    if "project_management.submissions.submit_on_behalf" in permissions and _project_scope(submission.task, membership, permissions):
        return
    raise PermissionDenied("Only the submitter or an authorized project manager may edit this draft.")


def _policy_snapshot(submission):
    return submission.policy_snapshot or system_default_policy_snapshot()


@transaction.atomic
def create_or_get_draft(*, company, actor, membership, task_id):
    task, permissions = _submission_task(company=company, task_id=task_id, actor=actor, membership=membership, for_create=True)
    existing = repositories.active_draft_for_task(task=task, lock=True)
    if existing:
        _can_edit_draft(submission=existing, actor=actor, membership=membership, company=company, permissions=permissions)
        return existing, False
    snapshot = task.submission_policy_snapshot or system_default_policy_snapshot()
    submission = repositories.create_submission(
        task=task, version=repositories.latest_submission_version(task=task) + 1,
        submitter=membership, submitter_membership_id_snapshot=membership.pk,
        subject=task.assignee, subject_membership_id_snapshot=task.assignee_membership_id_snapshot,
        policy=task.submission_policy, policy_snapshot=snapshot,
        reviewer=task.reviewer, reviewer_membership_id_snapshot=task.reviewer_membership_id_snapshot,
    )
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="submission.draft_created",
        target_type="task_submission", target_id=submission.pk,
        after_state={"task_id": str(task.pk), "version": submission.version, "policy": snapshot},
    )
    return submission, True


@transaction.atomic
def update_draft(*, company, actor, membership, submission_id, description):
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=submission_id, for_edit=True,
    )
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    snapshot = _policy_snapshot(submission)
    allowed = snapshot.get("allowed_evidence_types", [])
    clean_description = description.strip()
    if clean_description and "description" not in allowed:
        raise ValidationError({"description": "This policy does not allow written descriptions."})
    submission.description = clean_description
    repositories.save_submission(submission, fields=["description", "updated_at"])
    return submission


@transaction.atomic
def add_attachment(*, company, actor, membership, submission_id, evidence_type, upload):
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=submission_id, for_edit=True,
    )
    _require(permissions, "project_management.attachments.upload")
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    snapshot = _policy_snapshot(submission)
    if evidence_type not in {"image", "document", "video"} or evidence_type not in snapshot.get("allowed_evidence_types", []):
        raise ValidationError({"evidence_type": "This evidence type is not allowed by the effective policy."})
    if repositories.attachment_count(submission=submission) >= snapshot.get("maximum_attachment_count", 0):
        raise ValidationError({"file": "The maximum attachment count for this submission has been reached."})
    maximum = snapshot.get("maximum_file_size_bytes", {}).get(evidence_type, 0)
    try:
        info = validate_evidence_file(upload, evidence_type, maximum)
    except DjangoValidationError as exc:
        raise ValidationError(detail=exc.messages) from exc
    aggregate_limit = settings.PROJECT_MANAGEMENT_UPLOAD_MAX_SUBMISSION_BYTES
    if aggregate_limit <= 0 or repositories.attachment_total_bytes(submission=submission) + info["size"] > aggregate_limit:
        raise ValidationError({"file": f"This submission exceeds the {aggregate_limit} byte aggregate attachment limit."})
    attachment = TaskSubmissionAttachment(
        submission=submission, evidence_type=evidence_type,
        original_filename=info["original_filename"], validated_content_type=info["content_type"],
        file_size=info["size"], uploading_membership=membership,
        uploading_membership_id_snapshot=membership.pk,
    )
    try:
        attachment.file.save(info["original_filename"], upload, save=False)
    except Exception as exc:
        if attachment.file.name:
            _safe_delete_file(attachment.file.storage, attachment.file.name)
        logger.exception("Could not write private Project Management evidence")
        raise ValidationError("Private evidence storage is temporarily unavailable.") from exc
    try:
        repositories.save_attachment(attachment)
        repositories.create_audit_event(
            company=company, actor_membership=membership, event_type="submission.evidence_added",
            target_type="task_submission", target_id=submission.pk,
            after_state={"attachment_id": attachment.pk, "evidence_type": evidence_type, "file_size": info["size"]},
        )
    except Exception:
        try:
            attachment.file.storage.delete(attachment.file.name)
        except Exception:
            logger.exception("Could not clean private evidence after a database failure")
        raise
    return attachment


def _safe_delete_file(storage, name):
    try:
        storage.delete(name)
    except Exception:
        logger.exception("Could not delete private evidence file %s", name)


@transaction.atomic
def remove_attachment(*, company, actor, membership, attachment_id):
    attachment = repositories.submission_attachment(company=company, attachment_id=attachment_id)
    if attachment is None:
        raise NotFound("Attachment not found.")
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=attachment.submission_id, for_edit=True,
    )
    _require(permissions, "project_management.attachments.remove_draft")
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    storage, name = attachment.file.storage, attachment.file.name
    filename = attachment.original_filename
    repositories.delete_attachment(attachment)
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="submission.evidence_removed",
        target_type="task_submission", target_id=submission.pk,
        after_state={"attachment_id": attachment_id, "filename": filename},
    )
    transaction.on_commit(lambda: _safe_delete_file(storage, name))


@transaction.atomic
def add_link(*, company, actor, membership, submission_id, url):
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=submission_id, for_edit=True,
    )
    _require(permissions, "project_management.submissions.create")
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    if "external_link" not in _policy_snapshot(submission).get("allowed_evidence_types", []):
        raise ValidationError({"url": "External links are not allowed by the effective policy."})
    link = repositories.create_submission_link(
        submission=submission, url=url, created_by=membership,
        created_by_membership_id_snapshot=membership.pk,
    )
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="submission.link_added",
        target_type="task_submission", target_id=submission.pk, after_state={"link_id": link.pk},
    )
    return link


@transaction.atomic
def remove_link(*, company, actor, membership, link_id):
    link = repositories.submission_link(company=company, link_id=link_id)
    if link is None:
        raise NotFound("Submission link not found.")
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=link.submission_id, for_edit=True,
    )
    _require(permissions, "project_management.submissions.create")
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    url = link.url
    repositories.delete_submission_link(link)
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="submission.link_removed",
        target_type="task_submission", target_id=submission.pk, after_state={"link_id": link_id, "url": url},
    )


def list_submissions(*, company, actor, membership, task_id):
    task = repositories.task_for_company(company=company, task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")
    permissions = _permissions(actor, company)
    can_view = any(
        permission in permissions for permission in (
            "project_management.submissions.view_own",
            "project_management.submissions.view_project",
            "project_management.submissions.view_all",
        )
    )
    if not can_view:
        raise PermissionDenied("You do not have permission to view submissions.")
    qs = repositories.submissions_for_task(task=task)
    visible = []
    for submission in qs:
        if _can_view_submission(submission=submission, membership=membership, permissions=permissions):
            visible.append(submission)
    return visible


def get_submission(*, company, actor, membership, submission_id):
    submission, _permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=submission_id,
    )
    return submission


def _validate_submission(submission):
    snapshot = _policy_snapshot(submission)
    allowed = set(snapshot.get("allowed_evidence_types", []))
    required = set(snapshot.get("required_evidence_types", []))
    description = submission.description.strip()
    present = set(repositories.evidence_types_for_submission(submission=submission))
    if description:
        present.add("description")
    if repositories.link_count(submission=submission):
        present.add("external_link")
    if not present.issubset(allowed):
        raise ValidationError({"evidence": "The draft contains evidence not allowed by its policy."})
    minimum = snapshot.get("minimum_description_length", 0)
    if "description" in required and not description:
        raise ValidationError({"description": "A written description is required."})
    if description and len(description) < minimum:
        raise ValidationError({"description": f"Use at least {minimum} non-whitespace characters."})
    missing = required - present
    if missing:
        raise ValidationError({"evidence": f"Required evidence is missing: {', '.join(sorted(missing))}."})
    for index, group in enumerate(snapshot.get("requirement_groups", []), start=1):
        matched = len(set(group.get("types", [])) & present)
        if matched < group.get("minimum", 1):
            raise ValidationError({"requirement_groups": f"Alternative evidence requirement {index} is not satisfied."})


@transaction.atomic
def submit_draft(*, company, actor, membership, submission_id):
    probe = repositories.submission_for_company(company=company, submission_id=submission_id)
    if probe is None:
        raise NotFound("Submission not found.")
    # Global order: project -> task -> submission. The submission lock is taken
    # inside _get_scoped_submission, after the task lock.
    project, task, _ = lock_task_chain(company=company, task_id=probe.task_id)
    submission, permissions = _get_scoped_submission(
        company=company, actor=actor, membership=membership,
        submission_id=submission_id, for_edit=True,
    )
    if submission.task_id != task.pk:
        raise NotFound("Submission not found.")
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    if membership.pk != submission.subject_membership_id_snapshot:
        _require(permissions, "project_management.submissions.submit_on_behalf")
    else:
        _require(permissions, "project_management.submissions.create")
    require_open_project(project)
    if task.status != Task.Status.IN_PROGRESS:
        raise ValidationError({"task": "Only an in-progress task can receive a submission."})
    _validate_submission(submission)
    reviewer = policies.validate_submission_reviewer(
        company=company, task=task, submission=submission, actor=actor,
    )
    submitted_at = timezone.now()
    submission.status = TaskSubmission.Status.SUBMITTED
    submission.submitted_at = submitted_at
    if reviewer:
        submission.reviewer = reviewer
        submission.reviewer_membership_id_snapshot = reviewer.pk
    repositories.save_submission(submission, fields=["status", "submitted_at", "reviewer", "reviewer_membership_id_snapshot", "updated_at"])
    snapshot = _policy_snapshot(submission)
    task.status = Task.Status.IN_REVIEW if snapshot.get("review_required") else Task.Status.COMPLETED
    task.completed_at = None if snapshot.get("review_required") else submitted_at
    repositories.save_task(task, fields=["status", "completed_at", "updated_at"])
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="submission.submitted",
        target_type="task_submission", target_id=submission.pk,
        before_state={"task_status": Task.Status.IN_PROGRESS, "submission_status": TaskSubmission.Status.DRAFT},
        after_state={"task_status": task.status, "submission_status": submission.status, "version": submission.version},
    )
    link = f"/projects/tasks/{task.pk}"
    if reviewer and snapshot.get("review_required"):
        if submission.version > 1:
            notify_after_commit(
                event_type="project_management.submission.resubmitted", recipients=[reviewer.user],
                company=company, title="Work resubmitted",
                body=f"{task.title}: version {submission.version} was submitted after requested changes.",
                link=link, actor=actor, dedupe_key=f"pm-resubmitted:{submission.pk}",
            )
        else:
            notify_after_commit(
                event_type="project_management.submission.awaiting_review", recipients=[reviewer.user],
                company=company, title="Task submission awaits review",
                body=f"Submission {submission.version} is ready for review.",
                link=link, actor=actor, dedupe_key=f"pm-submission-review:{submission.pk}",
            )
    elif not snapshot.get("review_required"):
        notify_after_commit(
            event_type="project_management.task.completed",
            recipients=[task.assignee.user if task.assignee else None, task.project.manager.user if task.project.manager else None],
            company=company, title="Task completed", body=f"{task.title} was completed.",
            link=link, actor=actor, dedupe_key=f"pm-completed:{task.pk}",
        )
    return submission


def download_attachment(*, company, actor, membership, attachment_id):
    attachment = repositories.submission_attachment(company=company, attachment_id=attachment_id)
    if attachment is None:
        raise NotFound("Attachment not found.")
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.attachments.download")
    _require(permissions, "project_management.attachments.view")
    submission = attachment.submission
    if not _can_view_submission(submission=submission, membership=membership, permissions=permissions):
        raise NotFound("Attachment not found.")
    return attachment


def can_manage_draft(*, submission, actor, membership, company):
    permissions = _permissions(actor, company)
    _can_edit_draft(submission=submission, actor=actor, membership=membership, company=company, permissions=permissions)
    return permissions
