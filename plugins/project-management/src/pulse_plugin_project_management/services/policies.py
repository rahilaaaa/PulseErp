from copy import deepcopy

from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions, has_company_permission
from apps.memberships.models import CompanyMembership

from .. import repositories
from ..evidence import EVIDENCE_TYPES, policy_size_limits, system_default_policy_snapshot
from ..models import Project, Task, TaskSubmissionPolicy


def _permissions(actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, codename):
    if codename not in permissions:
        raise PermissionDenied("You do not have permission to perform this action.")


def policy_snapshot(policy, *, source="policy"):
    if policy is None:
        snapshot = system_default_policy_snapshot()
    else:
        snapshot = {
            "policy_id": policy.pk,
            "version": policy.version,
            "name": policy.name,
            "allowed_evidence_types": list(policy.allowed_evidence_types),
            "required_evidence_types": list(policy.required_evidence_types),
            "requirement_groups": deepcopy(policy.requirement_groups),
            "minimum_description_length": policy.minimum_description_length,
            "maximum_attachment_count": policy.maximum_attachment_count,
            "maximum_file_size_bytes": {
                "image": policy.maximum_image_size_bytes,
                "document": policy.maximum_document_size_bytes,
                "video": policy.maximum_video_size_bytes,
            },
            "review_required": policy.review_required,
            "reviewer_rule": policy.reviewer_rule,
        }
    snapshot["source"] = source
    return snapshot


def validate_configuration(*, company, data, existing=None):
    values = {
        field: data.get(field, getattr(existing, field, default))
        for field, default in {
            "allowed_evidence_types": ["description"],
            "required_evidence_types": ["description"],
            "requirement_groups": [],
            "minimum_description_length": 20,
            "maximum_attachment_count": 10,
            "maximum_image_size_bytes": 25 * 1024 * 1024,
            "maximum_document_size_bytes": 25 * 1024 * 1024,
            "maximum_video_size_bytes": 100 * 1024 * 1024,
            "review_required": True,
            "reviewer_rule": TaskSubmissionPolicy.ReviewerRule.PROJECT_MANAGER,
        }.items()
    }
    errors = {}
    allowed = values["allowed_evidence_types"]
    required = values["required_evidence_types"]
    if not isinstance(allowed, list) or not allowed or any(item not in EVIDENCE_TYPES for item in allowed) or len(set(allowed)) != len(allowed):
        errors["allowed_evidence_types"] = "Choose one or more unique supported evidence types."
    if not isinstance(required, list) or any(item not in EVIDENCE_TYPES for item in required) or len(set(required)) != len(required):
        errors["required_evidence_types"] = "Choose unique supported evidence types."
    elif isinstance(allowed, list) and not set(required).issubset(allowed):
        errors["required_evidence_types"] = "Every required evidence type must also be allowed."
    if values["minimum_description_length"] < 0 or values["minimum_description_length"] > 10000:
        errors["minimum_description_length"] = "Use a value from 0 to 10000 characters."
    if isinstance(allowed, list) and "description" not in allowed and values["minimum_description_length"]:
        errors["minimum_description_length"] = "Set the minimum to zero when descriptions are not allowed."
    if isinstance(allowed, list) and "description" in allowed and "description" in required and values["minimum_description_length"] < 1:
        errors["minimum_description_length"] = "A required description needs a positive minimum length."

    limits = policy_size_limits()
    if not 0 <= values["maximum_attachment_count"] <= settings.PROJECT_MANAGEMENT_UPLOAD_MAX_ATTACHMENTS:
        errors["maximum_attachment_count"] = f"The attachment limit must be between zero and {settings.PROJECT_MANAGEMENT_UPLOAD_MAX_ATTACHMENTS}."
    for evidence_type, field in (("image", "maximum_image_size_bytes"), ("document", "maximum_document_size_bytes"), ("video", "maximum_video_size_bytes")):
        if values[field] <= 0 or values[field] > limits[evidence_type]:
            errors[field] = f"The limit must be between 1 and {limits[evidence_type]} bytes."

    groups = values["requirement_groups"]
    if not isinstance(groups, list):
        errors["requirement_groups"] = "Provide a list of alternative evidence requirement groups."
    else:
        normalized = []
        seen = set()
        for index, group in enumerate(groups):
            if not isinstance(group, dict) or set(group) - {"types", "minimum"}:
                errors["requirement_groups"] = f"Group {index + 1} must have only types and minimum."
                continue
            types = group.get("types")
            minimum = group.get("minimum", 1)
            if not isinstance(types, list) or not types or any(item not in EVIDENCE_TYPES for item in types) or len(set(types)) != len(types):
                errors["requirement_groups"] = f"Group {index + 1} must contain unique supported evidence types."
                continue
            if isinstance(allowed, list) and not set(types).issubset(allowed):
                errors["requirement_groups"] = f"Every type in group {index + 1} must be allowed by this policy."
                continue
            if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1 or minimum > len(types):
                errors["requirement_groups"] = f"Group {index + 1} must require between one and its number of alternatives."
                continue
            key = (tuple(sorted(types)), minimum)
            if key in seen or set(types).issubset(required if isinstance(required, list) else []):
                errors["requirement_groups"] = f"Group {index + 1} duplicates or weakens another requirement."
                continue
            seen.add(key)
            normalized.append({"types": list(types), "minimum": minimum})
        values["requirement_groups"] = normalized
    if values["reviewer_rule"] not in TaskSubmissionPolicy.ReviewerRule.values:
        errors["reviewer_rule"] = "Choose a supported reviewer rule."
    if errors:
        raise ValidationError(errors)
    return values


def _policy_state(policy):
    return {
        "id": policy.pk, "name": policy.name, "version": policy.version,
        "is_active": policy.is_active, "is_company_default": policy.is_company_default,
        "allowed_evidence_types": policy.allowed_evidence_types,
        "required_evidence_types": policy.required_evidence_types,
        "requirement_groups": policy.requirement_groups,
        "review_required": policy.review_required, "reviewer_rule": policy.reviewer_rule,
    }


@transaction.atomic
def create_policy(*, company, actor, membership, data):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.create")
    config = validate_configuration(company=company, data=data)
    name = data["name"].strip()
    if not name or repositories.policy_name_exists(company=company, name=name):
        raise ValidationError({"name": "A policy with this name already exists or the name is empty."})
    make_default = bool(data.get("is_company_default", False))
    if make_default:
        if not data.get("is_active", True):
            raise ValidationError({"is_company_default": "An inactive policy cannot be the company default."})
        _require(permissions, "project_management.policies.assign")
        repositories.clear_company_default_policies(company=company)
    policy = repositories.create_policy(
        company=company, created_by=actor, name=name,
        description=data.get("description", "").strip(),
        is_active=data.get("is_active", True), is_company_default=make_default,
        **config,
    )
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.created",
        target_type="submission_policy", target_id=policy.pk, after_state=_policy_state(policy),
    )
    return policy


@transaction.atomic
def update_policy(*, company, actor, membership, policy_id, data):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.update")
    policy = repositories.lock_policy(company=company, policy_id=policy_id)
    if policy is None:
        raise NotFound("Submission policy not found.")
    before = _policy_state(policy)
    config = validate_configuration(company=company, data=data, existing=policy)
    name = data.get("name", policy.name).strip()
    if not name or repositories.policy_name_exists(company=company, name=name, exclude_id=policy.pk):
        raise ValidationError({"name": "A policy with this name already exists or the name is empty."})
    make_default = data.get("is_company_default", policy.is_company_default)
    is_active = data.get("is_active", policy.is_active)
    if policy.is_active and not is_active:
        raise ValidationError({"is_active": "Use the deactivate operation to deactivate a policy."})
    if make_default and not is_active:
        raise ValidationError({"is_company_default": "An inactive policy cannot be the company default."})
    if make_default and not policy.is_company_default:
        _require(permissions, "project_management.policies.assign")
        repositories.clear_company_default_policies(company=company, except_id=policy.pk)
    if not is_active:
        make_default = False
    fields = []
    changed = False
    for field in ("name", "description", *config.keys(), "is_active", "is_company_default"):
        value = {"name": name, "description": data.get("description", policy.description), **config,
                 "is_active": is_active, "is_company_default": make_default}[field]
        if getattr(policy, field) != value:
            setattr(policy, field, value)
            fields.append(field)
            if field not in {"is_active", "is_company_default"}:
                changed = True
    if changed:
        policy.version += 1
        fields.extend(("version", "updated_at"))
    if fields:
        repositories.save_policy(policy, fields=fields)
        repositories.create_audit_event(
            company=company, actor_membership=membership, event_type="policy.updated",
            target_type="submission_policy", target_id=policy.pk,
            before_state=before, after_state=_policy_state(policy),
        )
    return policy


@transaction.atomic
def deactivate_policy(*, company, actor, membership, policy_id):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.deactivate")
    policy = repositories.lock_policy(company=company, policy_id=policy_id)
    if policy is None:
        raise NotFound("Submission policy not found.")
    if not policy.is_active:
        return policy
    before = _policy_state(policy)
    policy.is_active = False
    policy.is_company_default = False
    repositories.save_policy(policy, fields=["is_active", "is_company_default", "updated_at"])
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.deactivated",
        target_type="submission_policy", target_id=policy.pk,
        before_state=before, after_state=_policy_state(policy),
    )
    return policy


@transaction.atomic
def set_company_default(*, company, actor, membership, policy_id):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.assign")
    if policy_id is None:
        previous = repositories.active_company_default_policy(company=company, lock=True)
        if previous:
            before = _policy_state(previous)
            repositories.clear_company_default_policies(company=company)
            repositories.create_audit_event(
                company=company, actor_membership=membership, event_type="policy.company_default_cleared",
                target_type="submission_policy", target_id=previous.pk,
                before_state=before, after_state={"is_company_default": False},
            )
        return None
    policy = repositories.lock_policy(company=company, policy_id=policy_id)
    if policy is None:
        raise NotFound("Submission policy not found.")
    if not policy.is_active:
        raise ValidationError({"policy": "An inactive policy cannot be the company default."})
    previous = repositories.active_company_default_policy(company=company, lock=True)
    if previous and previous.pk == policy.pk:
        return policy
    before = _policy_state(previous) if previous else {}
    repositories.clear_company_default_policies(company=company, except_id=policy.pk)
    policy.is_company_default = True
    repositories.save_policy(policy, fields=["is_company_default", "updated_at"])
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.company_default_changed",
        target_type="submission_policy", target_id=policy.pk,
        before_state=before, after_state=_policy_state(policy),
    )
    return policy


def _active_policy(*, company, policy_id):
    if policy_id is None:
        return None
    policy = repositories.policy_for_company(company=company, policy_id=policy_id)
    if policy is None:
        raise ValidationError({"policy_id": "Choose a policy in the active company."})
    if not policy.is_active:
        raise ValidationError({"policy_id": "Inactive policies cannot be assigned to new tasks."})
    return policy


def resolve_for_new_task(*, company, project, task_policy_id=None):
    if task_policy_id is not None:
        return _active_policy(company=company, policy_id=task_policy_id), "task"
    if project.default_submission_policy_id:
        policy = repositories.policy_for_company(company=company, policy_id=project.default_submission_policy_id)
        if policy is None:
            raise ValidationError({"policy": "The project submission policy is unavailable."})
        if policy.is_active:
            return policy, "project"
    policy = repositories.active_company_default_policy(company=company)
    return (policy, "company") if policy else (None, "system")


def effective_snapshot_for_new_task(*, company, project, task_policy_id=None):
    policy, source = resolve_for_new_task(company=company, project=project, task_policy_id=task_policy_id)
    return policy, policy_snapshot(policy, source=source)


def _active_reviewer(*, company, reviewer_id, subject_id, actor, field):
    if reviewer_id is None:
        raise ValidationError({field: "Assign an eligible reviewer before using a review-required policy."})
    reviewer = repositories.active_member_for_company(company=company, membership_id=reviewer_id)
    if reviewer is None:
        raise ValidationError({field: "Choose an active reviewer in this company."})
    if reviewer.pk == subject_id:
        raise ValidationError({field: "The task assignee cannot review their own submission."})
    if not has_company_permission(user=reviewer.user, company=company, permission="project_management.submissions.review"):
        raise ValidationError({field: "The selected reviewer does not have submission review permission."})
    return reviewer


@transaction.atomic
def assign_project_policy(*, company, actor, membership, project, policy_id):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.assign")
    locked = repositories.lock_project(company=company, project_id=project.pk)
    if locked is None:
        raise NotFound("Project not found.")
    if not (
        "project_management.projects.update" in permissions
        or "project_management.projects.manage_all" in permissions
        or ("project_management.projects.manage_assigned" in permissions and locked.manager_id == membership.pk)
    ):
        raise NotFound("Project not found.")
    policy = _active_policy(company=company, policy_id=policy_id)
    before = {"policy_id": locked.default_submission_policy_id}
    locked.default_submission_policy = policy
    repositories.save_project(locked)
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.project_assigned",
        target_type="project", target_id=locked.pk, before_state=before,
        after_state={"policy_id": policy.pk if policy else None},
    )
    return locked


@transaction.atomic
def assign_task_policy(*, company, actor, membership, task, policy_id, reviewer_membership_id=None):
    permissions = _permissions(actor, company)
    _require(permissions, "project_management.policies.assign")
    locked = repositories.lock_task(company=company, task_id=task.pk)
    if locked is None:
        raise NotFound("Task not found.")
    if not (
        "project_management.projects.manage_all" in permissions
        or ("project_management.projects.manage_assigned" in permissions and locked.project.manager_id == membership.pk)
    ):
        raise NotFound("Task not found.")
    if repositories.task_has_submissions(task=locked):
        raise ValidationError({"policy": "A task policy cannot change after a draft or submission exists."})
    policy = _active_policy(company=company, policy_id=policy_id)
    previous = {"policy_id": locked.submission_policy_id, "reviewer_id": locked.reviewer_membership_id_snapshot}
    source = "task" if policy else "project"
    if policy is None and locked.project.default_submission_policy_id:
        policy = _active_policy(company=company, policy_id=locked.project.default_submission_policy_id)
    if policy is None:
        policy = repositories.active_company_default_policy(company=company)
        source = "company" if policy else "system"
    reviewer = None
    reviewer_id = reviewer_membership_id
    if policy and policy.review_required:
        if reviewer_id:
            reviewer = _active_reviewer(company=company, reviewer_id=reviewer_id, subject_id=locked.assignee_membership_id_snapshot, actor=actor, field="reviewer_membership_id")
        elif policy.reviewer_rule == TaskSubmissionPolicy.ReviewerRule.PROJECT_MANAGER and locked.project.manager_id != locked.assignee_membership_id_snapshot:
            reviewer = _active_reviewer(company=company, reviewer_id=locked.project.manager_id, subject_id=locked.assignee_membership_id_snapshot, actor=actor, field="reviewer_membership_id")
        else:
            raise ValidationError({"reviewer_membership_id": "Assign an eligible reviewer other than the task assignee."})
        reviewer_id = reviewer.pk
    locked.submission_policy = policy
    locked.submission_policy_snapshot = policy_snapshot(policy, source=source)
    locked.reviewer = reviewer
    locked.reviewer_membership_id_snapshot = reviewer_id
    repositories.save_task(locked, fields=["submission_policy", "submission_policy_snapshot", "reviewer", "reviewer_membership_id_snapshot", "updated_at"])
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="policy.task_assigned",
        target_type="task", target_id=locked.pk, before_state=previous,
        after_state={"policy_id": locked.submission_policy_id, "reviewer_id": reviewer_id, "snapshot": locked.submission_policy_snapshot},
    )
    return locked


def validate_submission_reviewer(*, company, task, submission, actor):
    snapshot = task.submission_policy_snapshot or system_default_policy_snapshot()
    if not snapshot.get("review_required"):
        return None
    reviewer_id = task.reviewer_membership_id_snapshot or task.project.manager_id
    reviewer = repositories.active_member_for_company(company=company, membership_id=reviewer_id) if reviewer_id else None
    if reviewer is None:
        raise ValidationError({"reviewer": "An eligible active reviewer must be assigned before this work can be submitted."})
    if reviewer.pk in (submission.submitter_membership_id_snapshot, submission.subject_membership_id_snapshot):
        raise ValidationError({"reviewer": "The submitter and task assignee cannot approve their own submission."})
    if not has_company_permission(user=reviewer.user, company=company, permission="project_management.submissions.review"):
        raise ValidationError({"reviewer": "The assigned reviewer lacks submission review permission."})
    return reviewer


def policy_visible(*, actor, company):
    _require(_permissions(actor, company), "project_management.policies.view")
    return repositories.policies_for_company(company=company)
