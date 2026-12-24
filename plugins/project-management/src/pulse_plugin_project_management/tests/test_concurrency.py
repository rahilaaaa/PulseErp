"""PostgreSQL-backed concurrency tests for Project Management writes.

These use TransactionTestCase so every request commits for real and each thread
opens its own database connection. Interleavings are controlled rather than
timed: a HoldAt gate pauses one thread while it owns its row locks, the other
thread is confirmed to be waiting on a database lock, then the gate is released.
All waits are bounded, so a broken lock cannot hang the suite.

Runs only against the disposable test database created by Django's test runner.
"""

import threading
import time
from unittest import mock

from django.db import connection
from django.test import TransactionTestCase
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.notifications.models import Notification
from pulse_plugin_project_management import repositories
from pulse_plugin_project_management.models import Project, Task, TaskSubmission, TaskSubmissionReview
from pulse_plugin_project_management.services import reviews, submissions
from pulse_plugin_project_management.services import tasks as task_service


WAIT_SECONDS = 15
EXPECTED_CONFLICTS = (ValidationError, PermissionDenied, NotFound)


class HoldAt:
    """Wraps a repository call; pauses the named thread on its first call until released."""

    def __init__(self, holder_name, original):
        self.holder_name = holder_name
        self.original = original
        self.reached = threading.Event()
        self.release = threading.Event()
        self._paused = False

    def __call__(self, *args, **kwargs):
        if threading.current_thread().name == self.holder_name and not self._paused:
            self._paused = True
            self.reached.set()
            if not self.release.wait(WAIT_SECONDS):
                raise AssertionError("the held request was never released")
        return self.original(*args, **kwargs)


class Racer:
    """Runs service calls on separate threads, each with its own DB connection."""

    def __init__(self):
        self.outcomes = {}
        self.threads = {}

    def start(self, name, function, **kwargs):
        def target():
            try:
                self.outcomes[name] = ("ok", function(**kwargs))
            except Exception as exc:  # recorded and asserted by the test
                self.outcomes[name] = ("error", exc)
            finally:
                connection.close()

        thread = threading.Thread(target=target, name=name, daemon=True)
        self.threads[name] = thread
        thread.start()

    def wait_until_blocked(self):
        """Poll the database (bounded) until a request is waiting on a row lock."""
        deadline = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
                if cursor.fetchone()[0] >= 1:
                    return
            time.sleep(0.05)
        raise AssertionError("the competing request never waited on a database lock")

    def finish(self):
        for name, thread in self.threads.items():
            thread.join(WAIT_SECONDS)
            if thread.is_alive():
                raise AssertionError(f"{name} did not finish within {WAIT_SECONDS} seconds")
        return self.outcomes


class ConcurrencyBase(TransactionTestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Concurrent Co", industry="Technology", business_email="concurrent@test.invalid",
            phone="+911234567890", address_line_1="1 Test Road", city="Kannur",
            state="Kerala", postal_code="670001", country="India", status=Company.Status.ACTIVE,
        )
        self.manager = self.make_user("conc-manager")
        self.employee = self.make_user("conc-employee")
        self.reviewer2 = self.make_user("conc-second")
        self.manager_m = self.membership(self.manager)
        self.employee_m = self.membership(self.employee)
        self.reviewer2_m = self.membership(self.reviewer2)
        for codename in (
            "projects.manage_assigned", "tasks.create", "tasks.assign", "tasks.reassign",
            "tasks.cancel", "tasks.view_all", "submissions.review", "submissions.view_all",
        ):
            self.grant(self.manager_m, f"project_management.{codename}")
        for codename in ("tasks.view_own", "tasks.update_own_status", "submissions.create", "submissions.view_own"):
            self.grant(self.employee_m, f"project_management.{codename}")
        for codename in ("tasks.view_project", "submissions.review"):
            self.grant(self.reviewer2_m, f"project_management.{codename}")
        self.project = Project.objects.create(
            company=self.company, code="PRJ-CONC", name="Concurrency project",
            status=Project.Status.ACTIVE, manager=self.manager_m,
            manager_membership_id_snapshot=self.manager_m.pk,
        )
        for member in (self.manager_m, self.employee_m, self.reviewer2_m):
            repositories.add_project_member(project=self.project, membership=member, actor=self.manager)

    def make_user(self, name):
        return User.objects.create_user(email=f"{name}@test.invalid", password="secret")

    def membership(self, user):
        return CompanyMembership.objects.create(
            user=user, company=self.company, role=CompanyMembership.Role.MEMBER,
            status=CompanyMembership.Status.ACTIVE,
        )

    def grant(self, membership, codename):
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={"name": codename, "module_key": "project_management", "source": Permission.Source.PLUGIN, "is_active": True},
        )
        role, _ = CompanyRole.objects.get_or_create(
            company=self.company, slug=f"conc-{membership.pk}", defaults={"name": f"Concurrency role {membership.pk}"},
        )
        MembershipRole.objects.get_or_create(membership=membership, role=role)
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def submitted_task(self):
        """Create a task, submit v1 for review and return (task_id, submission_id)."""
        task = task_service.create_task(
            company=self.company, actor=self.manager, membership=self.manager_m, project_id=self.project.pk,
            data={"title": "Prepare rollout", "description": "", "priority": "medium", "assignee_membership_id": self.employee_m.pk},
        )
        task_service.start_task(company=self.company, membership=self.employee_m, actor=self.employee, task_id=task.pk)
        draft, _ = submissions.create_or_get_draft(company=self.company, actor=self.employee, membership=self.employee_m, task_id=task.pk)
        submissions.update_draft(company=self.company, actor=self.employee, membership=self.employee_m, submission_id=draft.pk, description="Design prototype and checks.")
        submissions.submit_draft(company=self.company, actor=self.employee, membership=self.employee_m, submission_id=draft.pk)
        return task.pk, draft.pk

    def decide(self, *, submission_id, decision="approved", feedback="", version=1, actor=None, membership=None):
        return {
            "company": self.company, "actor": actor or self.manager, "membership": membership or self.manager_m,
            "submission_id": submission_id, "decision": decision, "feedback": feedback, "version": version,
        }

    def assert_conflict(self, outcome):
        self.assertEqual(outcome[0], "error", outcome)
        self.assertIsInstance(outcome[1], EXPECTED_CONFLICTS, f"unexpected error type: {outcome[1]!r}")

    def assert_success(self, outcome):
        self.assertEqual(outcome[0], "ok", outcome)

    def count_notifications(self, event_type, user):
        return Notification.objects.filter(recipient=user, event_type=event_type).count()


class ReviewConcurrencyTests(ConcurrencyBase):
    def test_simultaneous_approvals_produce_exactly_one_decision(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        gate = HoldAt("first", repositories.create_review)
        with mock.patch.object(repositories, "create_review", gate):
            racer.start("first", reviews.decide_submission, **self.decide(submission_id=submission_id))
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("second", reviews.decide_submission, **self.decide(submission_id=submission_id))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["first"])
        self.assert_conflict(outcomes["second"])
        self.assertEqual(TaskSubmissionReview.objects.filter(submission_id=submission_id).count(), 1)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)
        self.assertEqual(TaskSubmission.objects.get(pk=submission_id).status, TaskSubmission.Status.SUBMITTED)
        self.assertEqual(self.count_notifications("project_management.submission.approved", self.employee), 1)

    def test_approval_versus_request_changes_keeps_only_the_first_decision(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        gate = HoldAt("first", repositories.create_review)
        with mock.patch.object(repositories, "create_review", gate):
            racer.start("first", reviews.decide_submission, **self.decide(submission_id=submission_id))
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("second", reviews.decide_submission, **self.decide(
                submission_id=submission_id, decision="changes_requested", feedback="Add the rollback plan.",
            ))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["first"])
        self.assert_conflict(outcomes["second"])
        review = TaskSubmissionReview.objects.get(submission_id=submission_id)
        self.assertEqual(review.decision, "approved")
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)
        self.assertEqual(self.count_notifications("project_management.submission.changes_requested", self.employee), 0)

    def test_approval_before_reassignment_completes_task_and_rejects_reassignment(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        gate = HoldAt("approve", repositories.create_review)
        with mock.patch.object(repositories, "create_review", gate):
            racer.start("approve", reviews.decide_submission, **self.decide(submission_id=submission_id))
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("reassign", reviews.reassign_reviewer, company=self.company, actor=self.manager,
                        membership=self.manager_m, task_id=task_id, reviewer_membership_id=self.reviewer2_m.pk)
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["approve"])
        self.assert_conflict(outcomes["reassign"])
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)
        # The default policy resolves the project manager onto the submission; a rejected reassignment must not move it.
        self.assertEqual(TaskSubmission.objects.get(pk=submission_id).reviewer_membership_id_snapshot, self.manager_m.pk)

    def test_reassignment_before_approval_revokes_the_previous_reviewer(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        gate = HoldAt("reassign", repositories.save_task)
        with mock.patch.object(repositories, "save_task", gate):
            racer.start("reassign", reviews.reassign_reviewer, company=self.company, actor=self.manager,
                        membership=self.manager_m, task_id=task_id, reviewer_membership_id=self.reviewer2_m.pk)
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("approve", reviews.decide_submission, **self.decide(submission_id=submission_id))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["reassign"])
        self.assert_conflict(outcomes["approve"])
        self.assertIsInstance(outcomes["approve"][1], PermissionDenied)
        self.assertFalse(TaskSubmissionReview.objects.filter(submission_id=submission_id).exists())
        task = Task.objects.get(pk=task_id)
        self.assertEqual(task.status, Task.Status.IN_REVIEW)
        self.assertEqual(task.reviewer_membership_id_snapshot, self.reviewer2_m.pk)

    def test_review_versus_resubmission_keeps_previous_version_decision_unchanged(self):
        task_id, v1_id = self.submitted_task()
        reviews.decide_submission(**self.decide(submission_id=v1_id, decision="changes_requested", feedback="Add the rollback plan."))
        v2, _ = submissions.create_or_get_draft(company=self.company, actor=self.employee, membership=self.employee_m, task_id=task_id)
        submissions.update_draft(company=self.company, actor=self.employee, membership=self.employee_m, submission_id=v2.pk, description="Added the rollback plan and checks.")
        racer = Racer()
        gate = HoldAt("resubmit", repositories.save_submission)
        with mock.patch.object(repositories, "save_submission", gate):
            racer.start("resubmit", submissions.submit_draft, company=self.company, actor=self.employee,
                        membership=self.employee_m, submission_id=v2.pk)
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("stale_review", reviews.decide_submission, **self.decide(submission_id=v1_id, version=1))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["resubmit"])
        self.assert_conflict(outcomes["stale_review"])
        v1 = TaskSubmission.objects.get(pk=v1_id)
        self.assertEqual(v1.status, TaskSubmission.Status.SUBMITTED)
        self.assertEqual(v1.version, 1)
        self.assertEqual(TaskSubmissionReview.objects.get(submission_id=v1_id).decision, "changes_requested")
        self.assertFalse(TaskSubmissionReview.objects.filter(submission_id=v2.pk).exists())
        self.assertEqual(TaskSubmission.objects.get(pk=v2.pk).status, TaskSubmission.Status.SUBMITTED)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)
        self.assertEqual(self.count_notifications("project_management.submission.resubmitted", self.manager), 1)

    def test_approval_before_cancellation_completes_task_and_rejects_cancel(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        gate = HoldAt("approve", repositories.create_review)
        with mock.patch.object(repositories, "create_review", gate):
            racer.start("approve", reviews.decide_submission, **self.decide(submission_id=submission_id))
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("cancel", task_service.cancel_task, company=self.company, membership=self.manager_m,
                        actor=self.manager, task_id=task_id)
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["approve"])
        self.assert_conflict(outcomes["cancel"])
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)

    def test_cancellation_before_approval_is_refused_while_review_is_pending(self):
        task_id, submission_id = self.submitted_task()
        racer = Racer()
        # Pause the cancelling request after it holds the project lock, before the task lock.
        gate = HoldAt("cancel", repositories.lock_task)
        with mock.patch.object(repositories, "lock_task", gate):
            racer.start("cancel", task_service.cancel_task, company=self.company, membership=self.manager_m,
                        actor=self.manager, task_id=task_id)
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("approve", reviews.decide_submission, **self.decide(submission_id=submission_id))
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_conflict(outcomes["cancel"])
        self.assert_success(outcomes["approve"])
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)


class SubmissionConcurrencyTests(ConcurrencyBase):
    def test_duplicate_submit_creates_one_submission_and_one_notification(self):
        task_id, draft_id = self.draft_ready_task()
        racer = Racer()
        gate = HoldAt("first", repositories.save_submission)
        with mock.patch.object(repositories, "save_submission", gate):
            racer.start("first", submissions.submit_draft, company=self.company, actor=self.employee,
                        membership=self.employee_m, submission_id=draft_id)
            self.assertTrue(gate.reached.wait(WAIT_SECONDS))
            racer.start("second", submissions.submit_draft, company=self.company, actor=self.employee,
                        membership=self.employee_m, submission_id=draft_id)
            racer.wait_until_blocked()
            gate.release.set()
            outcomes = racer.finish()
        self.assert_success(outcomes["first"])
        self.assert_conflict(outcomes["second"])
        self.assertEqual(TaskSubmission.objects.filter(task_id=task_id, status=TaskSubmission.Status.SUBMITTED).count(), 1)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)
        self.assertEqual(self.count_notifications("project_management.submission.awaiting_review", self.manager), 1)

    def test_concurrent_draft_requests_return_one_draft(self):
        task = task_service.create_task(
            company=self.company, actor=self.manager, membership=self.manager_m, project_id=self.project.pk,
            data={"title": "Draft race", "description": "", "priority": "medium", "assignee_membership_id": self.employee_m.pk},
        )
        task_service.start_task(company=self.company, membership=self.employee_m, actor=self.employee, task_id=task.pk)
        racer = Racer()
        for name in ("one", "two"):
            racer.start(name, submissions.create_or_get_draft, company=self.company, actor=self.employee,
                        membership=self.employee_m, task_id=task.pk)
        outcomes = racer.finish()
        self.assert_success(outcomes["one"])
        self.assert_success(outcomes["two"])
        created_flags = sorted([outcomes["one"][1][1], outcomes["two"][1][1]])
        self.assertEqual(created_flags, [False, True])
        self.assertEqual(TaskSubmission.objects.filter(task_id=task.pk, status=TaskSubmission.Status.DRAFT).count(), 1)

    def draft_ready_task(self):
        task = task_service.create_task(
            company=self.company, actor=self.manager, membership=self.manager_m, project_id=self.project.pk,
            data={"title": "Duplicate submit", "description": "", "priority": "medium", "assignee_membership_id": self.employee_m.pk},
        )
        task_service.start_task(company=self.company, membership=self.employee_m, actor=self.employee, task_id=task.pk)
        draft, _ = submissions.create_or_get_draft(company=self.company, actor=self.employee, membership=self.employee_m, task_id=task.pk)
        submissions.update_draft(company=self.company, actor=self.employee, membership=self.employee_m, submission_id=draft.pk, description="Design prototype and checks.")
        return task.pk, draft.pk
