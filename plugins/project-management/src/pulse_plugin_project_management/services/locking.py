"""Row-locking order for Project Management writes.

Global order: project -> task -> submission.

Every service that locks more than one of these records must acquire them
through ``lock_task_chain`` so no two code paths can wait on each other in
opposite directions. Records are never locked in the reverse order, and each
type holds at most one row per chain, so there is no ordering problem among
rows of the same type.

Callers must revalidate state after this returns: rows are re-read under the
lock, and no model instance loaded before locking is trusted for status,
version, reviewer or assignment checks.
"""

from rest_framework.exceptions import NotFound, ValidationError

from .. import repositories
from ..models import Project


OPEN_PROJECT_STATUSES = (Project.Status.ACTIVE, Project.Status.ON_HOLD)


def lock_task_chain(*, company, task_id, submission_id=None):
    """Lock project, then task, then (optionally) submission. Returns the locked rows."""
    probe = repositories.task_for_company(company=company, task_id=task_id)
    if probe is None:
        raise NotFound("Task not found.")
    project = repositories.lock_project(company=company, project_id=probe.project_id)
    if project is None:
        raise NotFound("Project not found.")
    task = repositories.lock_task(company=company, task_id=task_id)
    if task is None:
        raise NotFound("Task not found.")
    submission = None
    if submission_id is not None:
        submission = repositories.lock_submission(company=company, submission_id=submission_id)
        if submission is None or submission.task_id != task.pk:
            raise NotFound("Submission not found.")
    return project, task, submission


def require_open_project(project):
    if project.status not in OPEN_PROJECT_STATUSES:
        raise ValidationError({"project": "This project is closed to task work."})
