import logging
import os

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions

from .. import repositories
from ..evidence import DOCUMENT_EXTENSIONS, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, validate_evidence_file
from ..models import TaskCommentAttachment
from . import tasks as task_service
from .notify import notify_after_commit


MAX_COMMENT_LENGTH = 2000
MAX_COMMENT_ATTACHMENTS = 5
logger = logging.getLogger(__name__)


def _permissions(actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, codename):
    if codename not in permissions:
        raise PermissionDenied("You do not have permission to perform this action.")


def _display_name(membership):
    if membership is None:
        return ""
    user = membership.user
    return user.get_full_name().strip() or user.email


def list_comments(*, company, actor, membership, task_id):
    task, permissions = task_service._visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    _require(permissions, "project_management.comments.view")
    return list(repositories.comments_for_task(task=task).prefetch_related("attachments"))


def get_comment_attachment(*, company, actor, membership, attachment_id):
    attachment = TaskCommentAttachment.objects.select_related("comment__task").filter(pk=attachment_id, comment__task__project__company=company).first()
    if attachment is None:
        raise NotFound("Comment file not found.")
    task, permissions = task_service._visible_task(company=company, membership=membership, actor=actor, task_id=attachment.comment.task_id)
    _require(permissions, "project_management.comments.view")
    return attachment


@transaction.atomic
def add_comment(*, company, actor, membership, task_id, body, uploads=()):
    task, permissions = task_service._visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    _require(permissions, "project_management.comments.create")
    body = (body or "").strip()
    uploads = list(uploads)
    if not body and not uploads:
        raise ValidationError({"body": "Write a comment or attach a file before sending."})
    if len(body) > MAX_COMMENT_LENGTH:
        raise ValidationError({"body": f"Use at most {MAX_COMMENT_LENGTH} characters."})
    if len(uploads) > MAX_COMMENT_ATTACHMENTS:
        raise ValidationError({"files": f"Attach at most {MAX_COMMENT_ATTACHMENTS} files."})
    validated = []
    total_bytes = 0
    for upload in uploads:
        extension = os.path.splitext(upload.name)[1].lower()
        evidence_type = ("image" if extension in IMAGE_EXTENSIONS else "document" if extension in DOCUMENT_EXTENSIONS else "video" if extension in VIDEO_EXTENSIONS else None)
        if evidence_type is None:
            raise ValidationError({"files": "Choose an image, document, or video in an allowed format."})
        maximum = getattr(settings, f"PROJECT_MANAGEMENT_UPLOAD_MAX_{evidence_type.upper()}_BYTES")
        try:
            info = validate_evidence_file(upload, evidence_type, maximum)
        except DjangoValidationError as exc:
            raise ValidationError({"files": exc.messages}) from exc
        total_bytes += info["size"]
        if total_bytes > settings.PROJECT_MANAGEMENT_UPLOAD_MAX_SUBMISSION_BYTES:
            raise ValidationError({"files": "The total attachment size is too large."})
        validated.append((upload, evidence_type, info))
    comment = repositories.create_comment(
        task=task, author=membership, author_membership_id_snapshot=membership.pk, body=body,
    )
    stored = []
    try:
        for upload, evidence_type, info in validated:
            attachment = TaskCommentAttachment(
                comment=comment, evidence_type=evidence_type,
                original_filename=info["original_filename"], validated_content_type=info["content_type"],
                file_size=info["size"],
            )
            attachment.file.save(info["original_filename"], upload, save=False)
            stored.append((attachment.file.storage, attachment.file.name))
            attachment.save()
    except Exception:
        for storage, name in stored:
            try:
                storage.delete(name)
            except Exception:
                logger.exception("Could not remove failed comment attachment")
        raise
    # Notify the other people involved, never the author (notify() also skips the actor).
    participants = [task.assignee, task.reviewer, task.project.manager]
    recipients = []
    seen = {membership.pk}
    for participant in participants:
        if participant is None or participant.pk in seen:
            continue
        seen.add(participant.pk)
        recipients.append(participant.user)
    notify_after_commit(
        event_type="project_management.task.commented", recipients=recipients, company=company,
        title="New task comment", body=f"{_display_name(membership)} commented on {task.title}.",
        link=f"/projects/tasks/{task.pk}", actor=actor, dedupe_key=f"pm-comment:{comment.pk}",
    )
    return comment


def task_activity(*, company, actor, membership, task_id):
    task, permissions = task_service._visible_task(company=company, membership=membership, actor=actor, task_id=task_id)
    _require(permissions, "project_management.activity.view")
    submission_ids = repositories.submission_ids_for_task(task=task)
    entries = []
    for event in repositories.audit_events_for_task(company=company, task=task, submission_ids=submission_ids):
        entries.append({
            "timestamp": event.created_at,
            "action": event.event_type,
            "actor_name": _display_name(event.actor),
            "detail": event.after_state,
            "_order": event.pk,
        })
    for assignment in repositories.assignments_for_task(task=task):
        entries.append({
            "timestamp": assignment.assigned_at,
            "action": "task.assigned" if assignment.from_membership_id is None else "task.reassigned",
            "actor_name": _display_name(assignment.actor),
            "detail": {"to_membership_id": assignment.to_membership_id_snapshot},
            "_order": assignment.pk,
        })
    for comment in repositories.comments_for_task(task=task):
        entries.append({
            "timestamp": comment.created_at,
            "action": "comment.added",
            "actor_name": _display_name(comment.author),
            "detail": {"comment_id": comment.pk},
            "_order": comment.pk,
        })
    entries.sort(key=lambda entry: (entry["timestamp"], entry["_order"]))
    for entry in entries:
        entry.pop("_order")
    return entries
