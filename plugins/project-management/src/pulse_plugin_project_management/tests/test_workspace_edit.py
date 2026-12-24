"""Atomic Edit Task command (acceptance E1-E4)."""
from unittest import mock

from apps.memberships.models import CompanyMembership

from .. import repositories
from ..models import Project, ProjectManagementAuditEvent, Task, TaskSubmission
from .support import add_pending_submission, grant
from .test_concurrency import WAIT_SECONDS, ConcurrencyBase, HoldAt, Racer
from .test_workspace_access import WorkspaceFixture
from ..services import submissions, tasks as task_service, workspace


class EditTaskTests(WorkspaceFixture):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        grant(cls.manager, "tasks.view_project", "projects.manage_assigned", "projects.view_own", "members.view",
              "tasks.update", "tasks.reassign", "tasks.assign", "policies.assign", "policies.view", "submissions.review")
        grant(cls.reviewer, "submissions.review")

    def setUp(self):
        self.login(self.manager)

    def revision(self):
        return self.client.get(self.url()).data["revision"]

    def patch(self, **data):
        data.setdefault("revision", self.revision())
        return self.client.patch(self.url(), data, format="json")

    def unchanged(self):
        task = Task.objects.get(pk=self.task.pk)
        self.assertEqual(task.title, "Visible work")
        self.assertEqual(task.assignee_membership_id_snapshot, self.employee.pk)
        self.assertEqual(task.assignment_history.count(), 0)
        self.assertFalse(ProjectManagementAuditEvent.objects.exists())

    def test_fields_and_people_commit_together(self):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            response = self.patch(title="Renamed", priority="high", start_date="2027-01-01", due_date="2027-01-05",
                                  assignee_membership_id=self.reviewer.pk, reviewer_membership_id=self.manager.pk)
        self.assertEqual(response.status_code, 200, response.data)
        task = Task.objects.get(pk=self.task.pk)
        self.assertEqual((task.title, task.priority, task.assignee_membership_id_snapshot,
                          task.reviewer_membership_id_snapshot), ("Renamed", "high", self.reviewer.pk, self.manager.pk))
        self.assertEqual(task.assignment_history.count(), 1)
        self.assertTrue(callbacks)

    def test_any_invalid_part_rolls_back_everything(self):
        cases = [
            dict(title="Renamed", reviewer_membership_id=self.employee.pk),  # subject cannot review
            dict(title="Renamed", reviewer_membership_id=self.outsider.pk),  # not on project, no grant
            dict(title="Renamed", assignee_membership_id=self.outsider.pk),
            dict(title="Renamed", due_date="2026-01-01", start_date="2026-02-01"),
            dict(title="Renamed", status="completed"),
            dict(title="Renamed", project_id=str(self.other_project.pk)),
            dict(title="Renamed", submission_policy_id=1),
        ]
        for data in cases:
            with self.captureOnCommitCallbacks(execute=False) as callbacks:
                response = self.patch(**data)
            self.assertEqual(response.status_code, 400, (data, response.data))
            self.assertEqual(callbacks, [], data)
            self.unchanged()

    def test_resulting_date_pair_is_validated(self):
        self.assertEqual(self.patch(start_date="2027-03-01").status_code, 200)
        self.assertEqual(self.patch(due_date="2027-02-01").status_code, 400)

    def test_stale_revision_conflicts(self):
        stale = self.revision()
        self.assertEqual(self.patch(title="First").status_code, 200)
        response = self.patch(revision=stale, title="Second")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Task.objects.get(pk=self.task.pk).title, "First")

    def test_draft_blocks_assignee_change(self):
        TaskSubmission.objects.create(
            task=self.task, version=1, submitter=self.employee, submitter_membership_id_snapshot=self.employee.pk,
            subject=self.employee, subject_membership_id_snapshot=self.employee.pk,
        )
        self.assertFalse(self.client.get(self.url()).data["actions"]["assignee"])
        self.assertEqual(self.patch(title="Renamed", assignee_membership_id=self.reviewer.pk).status_code, 403)
        self.unchanged()

    def test_closed_project_rejects_edit(self):
        revision = self.revision()
        Project.objects.filter(pk=self.project.pk).update(status=Project.Status.COMPLETED)
        self.assertIn(self.patch(revision=revision, title="Late").status_code, (403, 409))
        self.unchanged()

    def test_pending_review_follows_new_reviewer(self):
        Task.objects.filter(pk=self.task.pk).update(status=Task.Status.IN_REVIEW, reviewer=self.manager,
                                                    reviewer_membership_id_snapshot=self.manager.pk)
        pending = add_pending_submission(self.task, reviewer=self.manager)
        self.assertEqual(self.patch(reviewer_membership_id=self.reviewer.pk).status_code, 200)
        pending.refresh_from_db()
        self.assertEqual(pending.reviewer_membership_id_snapshot, self.reviewer.pk)
        self.assertIsNone(self.client.get(self.url()).data["pending"])

    def test_inactive_reviewer_rejected(self):
        CompanyMembership.objects.filter(pk=self.reviewer.pk).update(status=CompanyMembership.Status.SUSPENDED)
        self.assertEqual(self.patch(title="Renamed", reviewer_membership_id=self.reviewer.pk).status_code, 400)
        self.unchanged()

    def test_unchanged_values_have_no_effect(self):
        before = Task.objects.get(pk=self.task.pk).updated_at
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            response = self.patch(title="Visible work", assignee_membership_id=self.employee.pk)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Task.objects.get(pk=self.task.pk).updated_at, before)
        self.assertEqual(callbacks, [])
        self.unchanged()

    def test_reassignment_that_ends_visibility_returns_204(self):
        grant(self.employee, "tasks.view_own", "tasks.update", "tasks.reassign", "projects.manage_assigned",
              "projects.view_own", "members.view")
        Project.objects.filter(pk=self.project.pk).update(manager=self.employee)
        self.login(self.employee)
        response = self.patch(assignee_membership_id=self.reviewer.pk)
        self.assertEqual(response.status_code, 204)

    def test_reviewer_and_reassignment_together_when_visibility_ends(self):
        grant(self.employee, "tasks.view_own", "tasks.update", "tasks.reassign", "tasks.assign", "projects.manage_assigned",
              "projects.view_own", "members.view")
        Project.objects.filter(pk=self.project.pk).update(manager=self.employee)
        self.login(self.employee)
        response = self.patch(assignee_membership_id=self.reviewer.pk, reviewer_membership_id=self.manager.pk)
        self.assertEqual(response.status_code, 204, getattr(response, "data", None))
        task = Task.objects.get(pk=self.task.pk)
        self.assertEqual((task.assignee_membership_id_snapshot, task.reviewer_membership_id_snapshot),
                         (self.reviewer.pk, self.manager.pk))

    def test_reviewer_cannot_be_the_new_assignee(self):
        response = self.patch(assignee_membership_id=self.reviewer.pk, reviewer_membership_id=self.reviewer.pk)
        self.assertEqual(response.status_code, 400)
        self.unchanged()

    def test_policy_action_only_for_todo_without_versions(self):
        self.assertTrue(self.client.get(self.url()).data["actions"]["policy"])
        Task.objects.filter(pk=self.task.pk).update(status=Task.Status.IN_PROGRESS)
        self.assertFalse(self.client.get(self.url()).data["actions"]["policy"])


class ConcurrentEditTests(ConcurrencyBase):
    def setUp(self):
        super().setUp()
        for codename in ("tasks.update", "members.view", "projects.view_own"):
            self.grant(self.manager_m, f"project_management.{codename}")
        self.task = task_service.create_task(
            company=self.company, actor=self.manager, membership=self.manager_m, project_id=self.project.pk,
            data={"title": "Shared", "description": "", "priority": "medium", "assignee_membership_id": self.employee_m.pk},
        )
        self.context = dict(company=self.company, actor=self.manager, membership=self.manager_m, task_id=self.task.pk)

    def edit(self, **data):
        return dict(**self.context, data=data)

    def test_second_editor_with_same_revision_conflicts(self):
        revision = workspace.Workspace(**self.context).revision
        racer = Racer()
        gate = HoldAt("first", repositories.save_task)
        with mock.patch.object(repositories, "save_task", gate):
            racer.start("first", workspace.edit, **self.edit(revision=revision, title="First"))
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("second", workspace.edit, **self.edit(revision=revision, title="Second"))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["first"])
        self.assertIsInstance(outcomes["second"][1], workspace.EditConflict)
        self.assertEqual(Task.objects.get(pk=self.task.pk).title, "First")

    def test_draft_created_during_reassignment_blocks_it(self):
        task_service.start_task(company=self.company, membership=self.employee_m, actor=self.employee, task_id=self.task.pk)
        revision = workspace.Workspace(**self.context).revision
        racer = Racer()
        gate = HoldAt("draft", repositories.create_submission)
        with mock.patch.object(repositories, "create_submission", gate):
            racer.start("draft", submissions.create_or_get_draft, company=self.company, actor=self.employee,
                        membership=self.employee_m, task_id=self.task.pk)
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("edit", workspace.edit, **self.edit(
                revision=revision, title="Moved", assignee_membership_id=self.reviewer2_m.pk))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["draft"])
        self.assertEqual(outcomes["edit"][0], "error")
        task = Task.objects.get(pk=self.task.pk)
        self.assertEqual((task.title, task.assignee_membership_id_snapshot), ("Shared", self.employee_m.pk))
