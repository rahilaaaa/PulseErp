from unittest import mock

from django.test import TransactionTestCase
from rest_framework.test import APITestCase

from apps.authorization.models import Permission, RolePermission
from apps.memberships.models import CompanyMembership
from apps.notifications.models import Notification
from pulse_plugin_project_management import repositories
from pulse_plugin_project_management.models import (
    ProjectManagementAuditEvent, Task, TaskAssignmentHistory, TaskComment, TaskSubmission,
    TaskSubmissionReview,
)
from pulse_plugin_project_management.models import Project
from pulse_plugin_project_management.services import projects as project_service
from pulse_plugin_project_management.services import tasks as task_service

from .support import (
    API, add_member, add_review, enable_project_management, grant, make_company, make_membership,
    make_project, make_task, make_user,
)
from .test_concurrency import HoldAt, Racer


class LifecycleBase(APITestCase):
    def setUp(self):
        self.company = make_company("Lifecycle Co")
        enable_project_management(self.company)
        self.manager_user = make_user("lc-manager@test.invalid")
        self.employee_user = make_user("lc-employee@test.invalid")
        self.manager = make_membership(self.manager_user, self.company)
        self.employee = make_membership(self.employee_user, self.company)
        grant(
            self.manager, "projects.view_all", "projects.manage_all", "projects.change_status",
            "projects.complete", "projects.archive", "projects.update", "members.manage", "members.view",
            "tasks.view_all", "tasks.create", "tasks.assign", "tasks.reopen", "tasks.cancel", "tasks.update",
            "submissions.view_all", "submissions.review", "comments.view", "comments.create",
            "activity.view", "policies.view",
        )
        grant(self.employee, "tasks.view_own", "tasks.update_own_status", "submissions.view_own", "submissions.create")
        self.project = make_project(self.company, self.manager, code="PRJ-LC")
        add_member(self.project, self.employee, self.manager_user)
        self.client.force_authenticate(user=self.manager_user, token={"company_id": self.company.pk})

    def complete(self, project=None):
        return self.client.post(f"{API}projects/{(project or self.project).pk}/complete/")

    def archive(self, project=None):
        return self.client.post(f"{API}projects/{(project or self.project).pk}/archive/")


class CompletionTests(LifecycleBase):
    def test_refused_while_a_task_is_unfinished(self):
        make_task(self.project, self.employee, title="Still open", status=Task.Status.IN_PROGRESS)

        response = self.complete()

        self.assertEqual(response.status_code, 400)
        self.assertIn("1 task(s) are not finished", str(response.data))
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)

    def test_refused_while_a_submission_awaits_review(self):
        task = make_task(self.project, self.employee, title="Waiting", status=Task.Status.IN_REVIEW)
        TaskSubmission.objects.create(
            task=task, version=1, submitter=self.employee, submitter_membership_id_snapshot=self.employee.pk,
            subject=self.employee, subject_membership_id_snapshot=self.employee.pk,
            reviewer=self.manager, reviewer_membership_id_snapshot=self.manager.pk,
            description="Done", status=TaskSubmission.Status.SUBMITTED,
            submitted_at=task.created_at,
        )

        response = self.complete()

        self.assertEqual(response.status_code, 400)
        self.assertIn("await review", str(response.data))

    def test_completes_when_every_task_is_finished_or_cancelled(self):
        done = make_task(self.project, self.employee, title="Done", status=Task.Status.COMPLETED)
        make_task(self.project, self.employee, title="Dropped", status=Task.Status.CANCELLED)

        response = self.complete()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Project.Status.COMPLETED)
        self.assertIsNotNone(response.data["completed_at"])
        self.assertTrue(ProjectManagementAuditEvent.objects.filter(event_type="project.completed", target_id=str(self.project.pk)).exists())
        self.assertTrue(Task.objects.filter(pk=done.pk, status=Task.Status.COMPLETED).exists())

    def test_planned_projects_cannot_be_completed(self):
        planned = make_project(self.company, self.manager, code="PRJ-PLAN", status=Project.Status.PLANNED)
        self.assertEqual(self.complete(planned).status_code, 400)

    def test_completion_needs_its_own_permission(self):
        grant_less = make_membership(make_user("lc-noc@test.invalid"), self.company)
        grant(grant_less, "projects.view_all", "projects.manage_all")
        self.client.force_authenticate(user=grant_less.user, token={"company_id": self.company.pk})

        self.assertEqual(self.complete().status_code, 403)

    def test_only_the_project_manager_can_complete_without_manage_all(self):
        other = make_membership(make_user("lc-other@test.invalid"), self.company)
        grant(other, "projects.view_all", "projects.complete", "projects.manage_assigned")
        self.client.force_authenticate(user=other.user, token={"company_id": self.company.pk})

        self.assertEqual(self.complete().status_code, 404)

    def test_completed_project_is_closed_to_task_changes(self):
        task = make_task(self.project, self.employee, title="Old", status=Task.Status.COMPLETED)
        self.assertEqual(self.complete().status_code, 200)

        response = self.client.post(f"{API}tasks/{task.pk}/reopen/")

        self.assertEqual(response.status_code, 400)
        response = self.client.post(f"{API}projects/{self.project.pk}/members/", {"membership_id": self.employee.pk}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_status_endpoint_cannot_complete_a_project(self):
        response = self.client.post(f"{API}projects/{self.project.pk}/status/", {"status": "completed"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_project_patch_cannot_set_status(self):
        response = self.client.patch(f"{API}projects/{self.project.pk}/", {"status": "completed"}, format="json")
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)
        self.assertNotEqual(response.status_code, 500)


class ArchivingTests(LifecycleBase):
    def build_history(self):
        task = make_task(self.project, self.employee, title="History", status=Task.Status.IN_PROGRESS)
        add_review(task, TaskSubmissionReview.Decision.CHANGES_REQUESTED, reviewer=self.manager, feedback="Redo it")
        TaskComment.objects.create(task=task, author=self.manager, author_membership_id_snapshot=self.manager.pk, body="Noted")
        task.status = Task.Status.COMPLETED
        task.save(update_fields=["status"])
        add_review(task, TaskSubmissionReview.Decision.APPROVED, reviewer=self.manager, version=2)
        return task

    def snapshot(self, task):
        return {
            "tasks": Task.objects.filter(project=self.project).count(),
            "submissions": TaskSubmission.objects.filter(task=task).count(),
            "reviews": TaskSubmissionReview.objects.filter(submission__task=task).count(),
            "comments": TaskComment.objects.filter(task=task).count(),
            "assignments": TaskAssignmentHistory.objects.filter(task=task).count(),
            "audit": ProjectManagementAuditEvent.objects.filter(company=self.company).count(),
        }

    def test_archiving_needs_a_completed_or_cancelled_project(self):
        self.assertEqual(self.archive().status_code, 400)

    def test_archive_keeps_every_record(self):
        task = self.build_history()
        self.assertEqual(self.complete().status_code, 200)
        before = self.snapshot(task)

        response = self.archive()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Project.Status.ARCHIVED)
        self.assertEqual(self.snapshot(task)["tasks"], before["tasks"])
        self.assertEqual(self.snapshot(task)["submissions"], before["submissions"])
        self.assertEqual(self.snapshot(task)["reviews"], before["reviews"])
        self.assertEqual(self.snapshot(task)["comments"], before["comments"])
        self.assertEqual(self.snapshot(task)["assignments"], before["assignments"])
        self.assertTrue(ProjectManagementAuditEvent.objects.filter(event_type="project.archived").exists())

    def test_archived_project_is_read_only(self):
        self.build_history()
        self.complete()
        self.archive()
        other = make_membership(make_user("lc-new@test.invalid"), self.company)

        self.assertEqual(self.client.patch(f"{API}projects/{self.project.pk}/", {"name": "Renamed"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}projects/{self.project.pk}/members/", {"membership_id": other.pk}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}projects/{self.project.pk}/tasks/", {"title": "Late", "assignee_membership_id": self.employee.pk}, format="json").status_code, 400)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Project PRJ-LC")

    def test_archived_projects_still_show_history(self):
        task = self.build_history()
        self.complete()
        self.archive()

        response = self.client.get(f"{API}tasks/{task.pk}/activity/")

        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.data), 0)

    def test_archive_needs_its_own_permission(self):
        self.complete()
        limited = make_membership(make_user("lc-limited@test.invalid"), self.company)
        grant(limited, "projects.view_all", "projects.manage_all")
        self.client.force_authenticate(user=limited.user, token={"company_id": self.company.pk})
        self.assertEqual(self.archive().status_code, 403)


class CompletionConcurrencyTests(TransactionTestCase):
    """Completion takes the project lock first, so it cannot slip between a
    task transition and that transition's commit. Interleavings are gated, not timed."""

    def setUp(self):
        self.company = make_company("Lifecycle Race")
        enable_project_management(self.company)
        self.manager_user = make_user("race-manager@test.invalid")
        self.employee_user = make_user("race-employee@test.invalid")
        self.manager = make_membership(self.manager_user, self.company)
        self.employee = make_membership(self.employee_user, self.company)
        grant(self.manager, "projects.manage_all", "projects.complete", "tasks.reopen", "tasks.view_all", "tasks.update")
        grant(self.employee, "tasks.view_own", "tasks.update_own_status")
        self.project = make_project(self.company, self.manager, code="PRJ-RACE")
        add_member(self.project, self.employee, self.manager_user)

    def test_completion_waits_for_an_in_flight_reopen(self):
        task = make_task(self.project, self.employee, title="Cancelled earlier", status=Task.Status.CANCELLED)
        hold = HoldAt("reopen", repositories.lock_task)
        racer = Racer()

        with mock.patch.object(repositories, "lock_task", hold):
            racer.start(
                "reopen", task_service.reopen_task, company=self.company,
                membership=self.manager, actor=self.manager_user, task_id=task.pk,
            )
            self.assertTrue(hold.reached.wait(15), "reopen never reached the task lock")
            racer.start(
                "complete", project_service.complete_project, company=self.company,
                actor=self.manager_user, membership=self.manager, project_id=self.project.pk,
            )
            racer.wait_until_blocked()
            hold.release.set()

        outcomes = racer.finish()
        self.assertEqual(outcomes["reopen"][0], "ok")
        # The reopened task is open again, so completion must be refused.
        self.assertEqual(outcomes["complete"][0], "error")
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.TODO)

    def test_start_and_complete_never_leave_work_in_a_completed_project(self):
        task = make_task(self.project, self.employee, title="Starting", status=Task.Status.TODO)
        hold = HoldAt("start", repositories.lock_task)
        racer = Racer()

        with mock.patch.object(repositories, "lock_task", hold):
            racer.start("start", task_service.start_task, company=self.company, membership=self.employee, actor=self.employee_user, task_id=task.pk)
            self.assertTrue(hold.reached.wait(15))
            racer.start("complete", project_service.complete_project, company=self.company, actor=self.manager_user, membership=self.manager, project_id=self.project.pk)
            racer.wait_until_blocked()
            hold.release.set()

        outcomes = racer.finish()
        self.assertEqual(outcomes["start"][0], "ok")
        self.assertEqual(outcomes["complete"][0], "error")
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)
