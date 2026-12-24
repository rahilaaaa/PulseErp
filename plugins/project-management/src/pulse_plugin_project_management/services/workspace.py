"""Task-scoped eligibility and transactional edits for the workspace."""
from django.conf import settings
from django.db import transaction
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from .. import repositories as repo
from ..evidence import system_default_policy_snapshot
from ..models import Project, Task
from . import projects, reviews, submissions, tasks
from .locking import OPEN_PROJECT_STATUSES, lock_task_chain


class EditConflict(APIException):
    status_code = 409
    default_detail = "This task changed. Reload the current values before saving."


class Workspace:
    def __init__(self, *, company, actor, membership, task_id):
        self.context = dict(company=company, actor=actor, membership=membership)
        self.member = membership
        self.task, self.permissions = tasks._visible_task(**self.context, task_id=task_id)
        self.project = self.task.project
        self.manages = tasks._project_manageable(self.project, membership, self.permissions)
        self.open = self.project.status in OPEN_PROJECT_STATUSES
        self.project_scope = submissions._project_scope(self.task, membership, self.permissions)
        self.policy = self.task.submission_policy_snapshot or system_default_policy_snapshot()
        self.list_allowed = self.has("submissions.view_own", "submissions.view_project", "submissions.view_all")
        self.versions = repo.workspace_versions(
            self.task, membership,
            full=self.has("submissions.view_all") or (self.has("submissions.view_project") and self.project_scope),
            own=self.has("submissions.view_own"), reviewer=self.has("submissions.review"),
        )

    def has(self, *names):
        return any("project_management." + name in self.permissions for name in names)

    def require(self, allowed):
        if not allowed:
            raise PermissionDenied("You do not have access to this section.")

    @property
    def directory(self):
        return self.has("members.view") and bool(projects._can_view_project(
            project=self.project, membership=self.member, permissions=self.permissions,
        ))

    @property
    def revision(self):
        task = self.task
        state = (task.pk, task.updated_at, task.assignee_membership_id_snapshot,
                 task.reviewer_membership_id_snapshot, task.status, self.project.status)
        return salted_hmac("pm.workspace.edit", str(state)).hexdigest()

    def actions(self):
        task = self.task
        status = task.status
        own = task.assignee_membership_id_snapshot == self.member.pk
        active = self.project.status == Project.Status.ACTIVE
        editable = self.manages and self.open
        work = status == Task.Status.IN_PROGRESS and (
            self.has("submissions.create") if own else
            self.has("submissions.submit_on_behalf") and self.project_scope
        )
        can_select = editable and self.directory
        return {
            "directory": bool(self.directory),
            "edit": editable and self.has("tasks.update"),
            "assignee": can_select and self.has("tasks.reassign") and not repo.task_has_submissions(task=task),
            "reviewer": can_select and self.has("tasks.assign", "tasks.reassign")
                        and status in (Task.Status.TODO, Task.Status.IN_PROGRESS, Task.Status.IN_REVIEW)
                        and bool(self.policy.get("review_required")),
            "policy": self.manages and status == Task.Status.TODO and self.has("policies.assign")
                      and self.has("policies.view") and not repo.task_has_submissions(task=task),
            "start": active and own and status == Task.Status.TODO and self.has("tasks.update_own_status"),
            "cancel": editable and status in (Task.Status.TODO, Task.Status.IN_PROGRESS) and self.has("tasks.cancel"),
            "reopen": self.manages and active and status == Task.Status.CANCELLED and self.has("tasks.reopen"),
            "work": work,
            "submit": work and self.open,
            "draft": work and repo.active_draft_for_task(task=task) is not None,
            "submissions": self.list_allowed,
            "reviews": self.list_allowed,
            "comments": self.has("comments.view"),
            "comment": self.has("comments.create"),
            "activity": self.has("activity.view"),
            "files": self.has("attachments.view"),
            "project": bool(projects._can_view_project(project=self.project, membership=self.member, permissions=self.permissions)),
        }

    def pending(self):
        if self.task.status != Task.Status.IN_REVIEW or not self.open or not self.has("submissions.review"):
            return None
        row = repo.pending_submission_for_task(task=self.task)
        if (row and row.reviewer_membership_id_snapshot == self.member.pk
                and self.member.pk not in (row.subject_membership_id_snapshot, row.submitter_membership_id_snapshot)
                and row.version == repo.latest_submission_version(task=self.task)
                and reviews._reviewer_in_project(self.project, self.member)):
            return row.pk
        return None

    def summary(self):
        return {
            "revision": self.revision, "actions": self.actions(), "pending": self.pending(),
            "aggregate_limit": settings.PROJECT_MANAGEMENT_UPLOAD_MAX_SUBMISSION_BYTES,
        }

    def detail(self, pk):
        self.require(self.list_allowed or self.has("submissions.review"))
        row = self.versions.filter(pk=pk).prefetch_related("attachments", "links").first()
        if row is None:
            raise NotFound("Submission not found.")
        return row


@transaction.atomic
def edit(*, company, actor, membership, task_id, data):
    context = dict(company=company, actor=actor, membership=membership, task_id=task_id)
    lock_task_chain(company=company, task_id=task_id)
    scope = Workspace(**context)
    if data.pop("revision") != scope.revision:
        raise EditConflict()
    task = scope.task
    stored = {"assignee_membership_id": "assignee_membership_id_snapshot",
              "reviewer_membership_id": "reviewer_membership_id_snapshot"}
    # Unchanged values are skipped so they gain no new restriction and produce no effects.
    data = {key: value for key, value in data.items() if value != getattr(task, stored.get(key, key))}
    assignee = data.pop("assignee_membership_id", None)
    reviewer = data.pop("reviewer_membership_id", None)
    if not (data or assignee or reviewer):
        return scope
    actions = scope.actions()
    scope.require((not data or actions["edit"]) and (not assignee or actions["assignee"])
                  and (not reviewer or actions["reviewer"]))
    # Existing services share this outer transaction, including their on_commit callbacks.
    # Reassignment can remove view_own, so it runs last, after every other change is authorized
    # and applied. The reviewer is checked against the resulting assignee here because the
    # reviewer service only knows the current one.
    if reviewer and assignee and reviewer == assignee:
        raise ValidationError({"reviewer_membership_id": "The task assignee cannot review their own submission."})
    if data:
        tasks.update_task(**context, data=data)
    if reviewer:
        reviews.reassign_reviewer(**context, reviewer_membership_id=reviewer)
    if assignee:
        tasks.reassign_task(**context, assignee_membership_id=assignee)
    try:
        return Workspace(**context)
    except NotFound:
        return None
