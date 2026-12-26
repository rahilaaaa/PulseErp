import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.authorization.access import get_company_permissions
from .. import repositories
from ..models import Project



def _permissions(*, actor, company):
    return get_company_permissions(user=actor, company=company)


def _require(permissions, permission):
    if permission not in permissions:
        raise PermissionDenied("You do not have permission to perform this action.")


def _can_view_project(*, project, membership, permissions):
    if "project_management.projects.view_all" in permissions:
        return True
    return (
        "project_management.projects.view_own" in permissions
        and (
            project.manager_id == membership.pk
            or repositories.project_member(project=project, membership_id=membership.pk)
        )
    )


def _get_visible_project(*, company, membership, project_id, permissions):
    project = repositories.project_for_company(company=company, project_id=project_id)
    if project is None or not _can_view_project(
        project=project, membership=membership, permissions=permissions,
    ):
        raise NotFound("Project not found.")
    return project


def list_projects(*, company, membership, actor, search="", status="", project_type="", mine_only=False):
    permissions = _permissions(actor=actor, company=company)
    view_all = "project_management.projects.view_all" in permissions
    view_own = "project_management.projects.view_own" in permissions
    if mine_only and not view_own:
        raise PermissionDenied("You do not have permission to view your projects.")
    if not view_all and not view_own:
        raise PermissionDenied("You do not have permission to view projects.")
    return repositories.visible_projects(
        company=company, membership=membership, view_all=view_all and not mine_only,
        search=search, status=status, project_type=project_type,
    )


def get_project(*, company, membership, actor, project_id):
    return _get_visible_project(
        company=company, membership=membership, project_id=project_id,
        permissions=_permissions(actor=actor, company=company),
    )


def overview_project_counts(*, company, membership, actor):
    permissions = _permissions(actor=actor, company=company)
    if "project_management.projects.view_all" in permissions:
        return repositories.projects_for_company(company=company)
    if "project_management.projects.view_own" in permissions:
        return repositories.visible_projects(
            company=company, membership=membership, view_all=False,
        )
    return repositories.projects_for_company(company=company).none()


def _validate_project_data(*, company, data, existing=None):
    project_type = data.get("project_type", existing.project_type if existing else Project.Type.INTERNAL)
    client_reference = data.get("client_reference", existing.client_reference if existing else "")
    if project_type == Project.Type.CLIENT and not client_reference.strip():
        raise ValidationError({"client_reference": "A client name or reference is required for client projects."})
    if project_type == Project.Type.INTERNAL:
        data["client_reference"] = ""
    start_date = data.get("start_date", existing.start_date if existing else None)
    due_date = data.get("due_date", existing.due_date if existing else None)
    if start_date and due_date and due_date < start_date:
        raise ValidationError({"due_date": "Due date cannot be earlier than the start date."})
    manager_was_provided = "manager_id" in data or existing is None
    manager_id = data.get("manager_id", existing.manager_id if existing else None)
    manager = None
    if manager_id is not None:
        if existing is not None and manager_id == existing.manager_id:
            manager = existing.manager
        else:
            manager = repositories.memberships_for_company(
                company=company, membership_ids=[manager_id],
            ).first()
        if manager is None:
            raise ValidationError({"manager_membership_id": "Select an active member of this company."})
    if manager_was_provided:
        data["manager"] = manager
        data["manager_membership_id_snapshot"] = manager.pk if manager else None
        data.pop("manager_id", None)
    elif existing is not None:
        manager = existing.manager
    return manager


@transaction.atomic
def create_project(*, company, actor, membership, validated_data):
    permissions = _permissions(actor=actor, company=company)
    _require(permissions, "project_management.projects.create")
    data = dict(validated_data)
    if "default_submission_policy_id" in data:
        _require(permissions, "project_management.policies.assign")
        from .policies import _active_policy

        policy = _active_policy(company=company, policy_id=data.pop("default_submission_policy_id"))
        data["default_submission_policy"] = policy
    manager = _validate_project_data(company=company, data=data)
    data["code"] = f"PRJ-{uuid.uuid4().hex[:16].upper()}"
    project = repositories.create_project(company=company, actor=actor, data=data)
    if manager is not None:
        repositories.add_project_member(project=project, membership=manager, actor=actor)
    return project


@transaction.atomic
def update_project(*, company, actor, membership, project_id, validated_data):
    permissions = _permissions(actor=actor, company=company)
    if not {
        "project_management.projects.update",
        "project_management.projects.manage_assigned",
    }.intersection(permissions):
        raise PermissionDenied("You do not have permission to update projects.")
    project = repositories.lock_project(company=company, project_id=project_id)
    if project is None:
        raise NotFound("Project not found.")
    _reject_if_archived(project)
    can_manage_all = "project_management.projects.update" in permissions or "project_management.projects.manage_all" in permissions
    is_project_manager = project.manager_id == membership.pk
    if not can_manage_all and not (
        is_project_manager and "project_management.projects.manage_assigned" in permissions
    ):
        raise NotFound("Project not found.")
    data = dict(validated_data)
    policy_changed = "default_submission_policy_id" in data
    if policy_changed:
        _require(permissions, "project_management.policies.assign")
        from .policies import _active_policy

        policy = _active_policy(company=company, policy_id=data.pop("default_submission_policy_id"))
        data["default_submission_policy"] = policy
    old_manager_id = project.manager_id
    old_policy_id = project.default_submission_policy_id
    manager = _validate_project_data(company=company, data=data, existing=project)
    for field, value in data.items():
        setattr(project, field, value)
    repositories.save_project(project)
    if policy_changed and old_policy_id != project.default_submission_policy_id:
        repositories.create_audit_event(
            company=company, actor_membership=membership, event_type="policy.project_default_changed",
            target_type="project", target_id=project.pk,
            before_state={"policy_id": old_policy_id},
            after_state={"policy_id": project.default_submission_policy_id},
        )
    if manager and manager.pk != old_manager_id:
        existing_manager = repositories.project_member_by_id(
            project=project, membership_id=manager.pk,
        )
        if existing_manager and existing_manager.removed_at is not None:
            repositories.reactivate_project_member(
                row=existing_manager, membership=manager, actor=actor,
            )
        elif existing_manager is None:
            repositories.add_project_member(project=project, membership=manager, actor=actor)
    return project


def _reject_if_archived(project):
    if project.status == Project.Status.ARCHIVED:
        raise ValidationError({"project": "Archived projects are read-only."})


def _reject_if_closed_for_membership(project):
    if project.status in (Project.Status.COMPLETED, Project.Status.ARCHIVED):
        raise ValidationError({"project": "Members cannot change on a completed or archived project."})


def _visible_and_manageable(*, company, actor, membership, project_id):
    permissions = _permissions(actor=actor, company=company)
    project = _get_visible_project(
        company=company, membership=membership, project_id=project_id,
        permissions=permissions,
    )
    if project.manager_id != membership.pk and "project_management.projects.manage_all" not in permissions:
        raise NotFound("Project not found.")
    return project, permissions


def list_project_members(*, company, actor, membership, project_id):
    project = get_project(company=company, actor=actor, membership=membership, project_id=project_id)
    _require(_permissions(actor=actor, company=company), "project_management.members.view")
    return repositories.active_project_members(project=project)


def list_eligible_members(*, company, actor, membership, project_id=None):
    permissions = _permissions(actor=actor, company=company)
    broad_scope = {
        "project_management.members.manage",
        "project_management.projects.create",
        "project_management.projects.update",
        "project_management.projects.manage_all",
    }
    scoped_scope = {"project_management.projects.manage_assigned"}
    if project_id is None and not broad_scope.intersection(permissions):
        raise PermissionDenied("You do not have permission to assign project members.")
    if project_id is not None and not (broad_scope | scoped_scope).intersection(permissions):
        raise PermissionDenied("You do not have permission to assign project members.")
    project = None
    if project_id is not None:
        project, _permissions_value = _visible_and_manageable(
            company=company, actor=actor, membership=membership, project_id=project_id,
        )
    return repositories.eligible_project_memberships(company=company, project=project)


@transaction.atomic
def add_project_member(*, company, actor, membership, project_id, membership_id):
    project, permissions = _visible_and_manageable(
        company=company, actor=actor, membership=membership, project_id=project_id,
    )
    _require(permissions, "project_management.members.manage")
    project = repositories.lock_project(company=company, project_id=project_id)
    _reject_if_closed_for_membership(project)
    member = repositories.memberships_for_company(
        company=company, membership_ids=[membership_id],
    ).first()
    if member is None:
        raise ValidationError({"membership_id": "Select an active member of this company."})
    existing = repositories.project_member_by_id(project=project, membership_id=member.pk)
    if existing and existing.removed_at is None:
        raise ValidationError({"membership_id": "This member is already on the project."})
    if existing:
        return repositories.reactivate_project_member(row=existing, membership=member, actor=actor)
    return repositories.add_project_member(project=project, membership=member, actor=actor)


@transaction.atomic
def remove_project_member(*, company, actor, membership, project_id, membership_id):
    project, permissions = _visible_and_manageable(
        company=company, actor=actor, membership=membership, project_id=project_id,
    )
    _require(permissions, "project_management.members.manage")
    locked_project = repositories.lock_project(company=company, project_id=project_id)
    if locked_project is None:
        raise NotFound("Project not found.")
    project = locked_project
    _reject_if_closed_for_membership(project)
    row = repositories.project_member(project=project, membership_id=membership_id)
    if row is None:
        raise NotFound("Project member not found.")
    if project.manager_id == membership_id:
        raise ValidationError({"membership_id": "Assign a different project manager before removing this member."})
    if repositories.has_unfinished_tasks_for_member(project=project, membership_id=membership_id):
        raise ValidationError({
            "membership_id": "Reassign or cancel this member's unfinished tasks before removing them from the project.",
        })
    return repositories.remove_project_member(row=row, removed_at=timezone.now())


def _lock_manageable_project(*, company, actor, membership, project_id, permission):
    """Lock the project (the first lock in the global order) for a lifecycle action."""
    permissions = _permissions(actor=actor, company=company)
    _require(permissions, permission)
    project = repositories.lock_project(company=company, project_id=project_id)
    if project is None:
        raise NotFound("Project not found.")
    can_manage_all = "project_management.projects.manage_all" in permissions
    if not can_manage_all and project.manager_id != membership.pk:
        raise NotFound("Project not found.")
    return project


@transaction.atomic
def complete_project(*, company, actor, membership, project_id):
    """Explicit completion. Refused while any task is unfinished or awaiting review.

    Writers take the project lock before changing task or submission state, so
    the counts below are stable for the rest of this transaction.
    """
    project = _lock_manageable_project(
        company=company, actor=actor, membership=membership, project_id=project_id,
        permission="project_management.projects.complete",
    )
    if project.status not in (Project.Status.ACTIVE, Project.Status.ON_HOLD):
        raise ValidationError({"status": "Only active or on-hold projects can be completed."})
    blockers = repositories.completion_blockers(project=project)
    if blockers["unfinished_tasks"] or blockers["awaiting_review"]:
        raise ValidationError({
            "project": (
                f"{blockers['unfinished_tasks']} task(s) are not finished and "
                f"{blockers['awaiting_review']} submission(s) await review. "
                "Complete, cancel or resolve them before completing the project."
            ),
        })
    before = project.status
    project.status = Project.Status.COMPLETED
    project.completed_at = timezone.now()
    repositories.save_project(project)
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="project.completed",
        target_type="project", target_id=project.pk,
        before_state={"status": before}, after_state={"status": project.status},
    )
    return project


@transaction.atomic
def archive_project(*, company, actor, membership, project_id):
    """Archiving changes status only. Tasks, submissions, evidence, reviews,
    comments, assignment and activity history are kept."""
    project = _lock_manageable_project(
        company=company, actor=actor, membership=membership, project_id=project_id,
        permission="project_management.projects.archive",
    )
    if project.status not in (Project.Status.COMPLETED, Project.Status.CANCELLED):
        raise ValidationError({"status": "Only completed or cancelled projects can be archived."})
    before = project.status
    project.status = Project.Status.ARCHIVED
    repositories.save_project(project)
    repositories.create_audit_event(
        company=company, actor_membership=membership, event_type="project.archived",
        target_type="project", target_id=project.pk,
        before_state={"status": before}, after_state={"status": project.status},
    )
    return project
