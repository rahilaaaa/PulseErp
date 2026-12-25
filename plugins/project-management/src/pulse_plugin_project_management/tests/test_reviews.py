import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.notifications.models import Notification
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_project_management.models import (
    Project, Task, TaskCommentAttachment, TaskSubmission, TaskSubmissionReview,
)
from pulse_plugin_project_management.repositories import add_project_member
from pulse_plugin_project_management.storage import PrivateEvidenceStorage

BASE = "/api/plugins/project-management"


class ReviewWorkflowTests(APITestCase):
    def setUp(self):
        self.company = self.create_company("Review One")
        self.other_company = self.create_company("Review Two")
        self.manager = self.make_user("review-manager")
        self.employee = self.make_user("review-employee")
        self.reviewer2 = self.make_user("review-second")
        self.outsider = self.make_user("review-outsider")
        self.other_user = self.make_user("review-other")
        self.manager_m = self.membership(self.manager, self.company)
        self.employee_m = self.membership(self.employee, self.company)
        self.reviewer2_m = self.membership(self.reviewer2, self.company)
        self.outsider_m = self.membership(self.outsider, self.company)
        self.other_m = self.membership(self.other_user, self.other_company)
        ModuleCatalog.objects.create(
            key="project_management", name="Project Management", version="1.0",
            status=ModuleCatalog.Status.AVAILABLE, is_registered=True,
        )
        for company in (self.company, self.other_company):
            CompanyModule.objects.create(
                company=company, module_key="project_management",
                status=CompanyModule.Status.INSTALLED, is_enabled=True,
            )
        for codename in (
            "projects.view_all", "projects.create", "projects.manage_assigned", "tasks.view_all",
            "tasks.create", "tasks.assign", "tasks.reassign", "tasks.update", "tasks.cancel",
            "submissions.view_all", "submissions.review", "comments.view", "comments.create",
            "activity.view",
        ):
            self.grant(self.manager_m, f"project_management.{codename}")
        for codename in (
            "tasks.view_own", "tasks.update_own_status", "submissions.create",
            "submissions.view_own", "comments.view", "comments.create",
        ):
            self.grant(self.employee_m, f"project_management.{codename}")
        for codename in ("tasks.view_project", "submissions.review", "comments.view", "comments.create"):
            self.grant(self.reviewer2_m, f"project_management.{codename}")
        self.project = Project.objects.create(
            company=self.company, code="PRJ-REVIEW", name="Review project",
            status=Project.Status.ACTIVE, manager=self.manager_m,
            manager_membership_id_snapshot=self.manager_m.pk,
        )
        for member in (self.manager_m, self.employee_m, self.reviewer2_m):
            add_project_member(project=self.project, membership=member, actor=self.manager)

    # Helpers ---------------------------------------------------------------

    def make_user(self, name):
        return User.objects.create_user(email=f"{name}@test.invalid", password="secret")

    def create_company(self, name):
        return Company.objects.create(
            name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@test.invalid",
            phone="+911234567890", address_line_1="1 Test Road", city="Kannur",
            state="Kerala", postal_code="670001", country="India", status=Company.Status.ACTIVE,
        )

    def membership(self, user, company):
        return CompanyMembership.objects.create(
            user=user, company=company, role=CompanyMembership.Role.MEMBER,
            status=CompanyMembership.Status.ACTIVE,
        )

    def grant(self, membership, codename):
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={"name": codename, "module_key": "project_management", "source": Permission.Source.PLUGIN, "is_active": True},
        )
        role, _ = CompanyRole.objects.get_or_create(
            company=membership.company, slug=f"review-{membership.pk}",
            defaults={"name": f"Review role {membership.pk}"},
        )
        MembershipRole.objects.get_or_create(membership=membership, role=role)
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def act_as(self, user, company):
        self.client.force_authenticate(user=user, token={"company_id": company.pk})

    def create_task(self, title="Prepare rollout"):
        self.act_as(self.manager, self.company)
        response = self.client.post(
            f"{BASE}/projects/{self.project.pk}/tasks/",
            {"title": title, "assignee_membership_id": self.employee_m.pk}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return response.data["id"]

    def start_and_submit(self, task_id, description="Design prototype and checks."):
        self.act_as(self.employee, self.company)
        started = self.client.post(f"{BASE}/tasks/{task_id}/start/")
        self.assertEqual(started.status_code, status.HTTP_200_OK, started.data)
        draft = self.client.post(f"{BASE}/tasks/{task_id}/submissions/")
        self.assertIn(draft.status_code, (status.HTTP_200_OK, status.HTTP_201_CREATED), draft.data)
        self.client.patch(f"{BASE}/submissions/{draft.data['id']}/", {"description": description}, format="json")
        submitted = self.client.post(f"{BASE}/submissions/{draft.data['id']}/submit/")
        self.assertEqual(submitted.status_code, status.HTTP_200_OK, submitted.data)
        return submitted.data

    def decide(self, submission_id, decision, version, feedback=""):
        return self.client.post(
            f"{BASE}/submissions/{submission_id}/review/",
            {"decision": decision, "feedback": feedback, "version": version}, format="json",
        )

    # Tests -----------------------------------------------------------------

    def test_review_queue_requires_review_capability_and_lists_pending_work(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.outsider, self.company)
        self.assertEqual(self.client.get(f"{BASE}/task-reviews/").status_code, status.HTTP_403_FORBIDDEN)
        self.act_as(self.employee, self.company)
        self.assertEqual(self.client.get(f"{BASE}/task-reviews/").status_code, status.HTTP_403_FORBIDDEN)
        self.act_as(self.manager, self.company)
        queue = self.client.get(f"{BASE}/task-reviews/")
        self.assertEqual(queue.status_code, status.HTTP_200_OK, queue.data)
        ids = [item["submission_id"] for item in queue.data["results"]]
        self.assertEqual(ids, [submission["id"]])
        self.assertTrue(queue.data["results"][0]["can_decide"])

    def test_review_queue_orders_by_creation_newest_first(self):
        first = self.start_and_submit(self.create_task())
        second = self.start_and_submit(self.create_task())
        from datetime import timedelta
        from django.utils import timezone

        now = timezone.now()
        # Creation order must take priority over submission order.
        TaskSubmission.objects.filter(pk=first["id"]).update(
            created_at=now, submitted_at=now - timedelta(hours=2),
        )
        TaskSubmission.objects.filter(pk=second["id"]).update(
            created_at=now - timedelta(hours=1), submitted_at=now,
        )
        self.act_as(self.manager, self.company)
        response = self.client.get(f"{BASE}/task-reviews/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            [item["submission_id"] for item in response.data["results"]],
            [first["id"], second["id"]],
        )

    def test_approval_completes_task_and_keeps_submission_immutable(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.decide(submission["id"], "approved", version=1)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["review"]["decision"], "approved")
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)
        self.assertEqual(TaskSubmission.objects.get(pk=submission["id"]).status, TaskSubmission.Status.SUBMITTED)
        self.assertTrue(Notification.objects.filter(
            recipient=self.employee, event_type="project_management.submission.approved",
        ).exists())
        self.assertTrue(Notification.objects.filter(
            recipient=self.employee, event_type="project_management.task.completed",
        ).exists())

    def test_request_changes_requires_feedback_and_returns_task_to_progress(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        blank = self.decide(submission["id"], "changes_requested", version=1, feedback="   ")
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)
        self.assertFalse(TaskSubmissionReview.objects.exists())
        with self.captureOnCommitCallbacks(execute=True):
            response = self.decide(submission["id"], "changes_requested", version=1, feedback="Add the rollback plan.")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_PROGRESS)
        self.assertTrue(Notification.objects.filter(
            recipient=self.employee, event_type="project_management.submission.changes_requested",
        ).exists())

    def test_resubmission_creates_new_version_and_preserves_previous_review(self):
        task_id = self.create_task()
        first = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        self.decide(first["id"], "changes_requested", version=1, feedback="Add the rollback plan.")
        self.act_as(self.employee, self.company)
        draft = self.client.post(f"{BASE}/tasks/{task_id}/submissions/")
        self.assertEqual(draft.status_code, status.HTTP_201_CREATED, draft.data)
        self.assertEqual(draft.data["version"], 2)
        self.client.patch(f"{BASE}/submissions/{draft.data['id']}/", {"description": "Added the rollback plan and checks."}, format="json")
        with self.captureOnCommitCallbacks(execute=True):
            resubmitted = self.client.post(f"{BASE}/submissions/{draft.data['id']}/submit/")
        self.assertEqual(resubmitted.status_code, status.HTTP_200_OK, resubmitted.data)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)
        self.assertTrue(Notification.objects.filter(
            recipient=self.manager, event_type="project_management.submission.resubmitted",
        ).exists())
        self.assertEqual(TaskSubmissionReview.objects.get(submission_id=first["id"]).decision, "changes_requested")
        self.act_as(self.manager, self.company)
        self.assertEqual(self.decide(draft.data["id"], "approved", version=2).status_code, status.HTTP_200_OK)
        self.assertEqual(TaskSubmissionReview.objects.get(submission_id=first["id"]).decision, "changes_requested")
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.COMPLETED)

    def test_self_review_and_unauthorized_decisions_are_rejected(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.employee, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_403_FORBIDDEN)
        self.act_as(self.outsider, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_403_FORBIDDEN)
        self.act_as(self.reviewer2, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)

    def test_assignee_cannot_be_their_own_reviewer_at_submission(self):
        self.act_as(self.manager, self.company)
        created = self.client.post(
            f"{BASE}/projects/{self.project.pk}/tasks/",
            {"title": "Self task", "assignee_membership_id": self.manager_m.pk}, format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.grant(self.manager_m, "project_management.tasks.update_own_status")
        self.grant(self.manager_m, "project_management.submissions.create")
        started = self.client.post(f"{BASE}/tasks/{created.data['id']}/start/")
        self.assertEqual(started.status_code, status.HTTP_200_OK, started.data)
        draft = self.client.post(f"{BASE}/tasks/{created.data['id']}/submissions/")
        self.client.patch(f"{BASE}/submissions/{draft.data['id']}/", {"description": "Design prototype and checks."}, format="json")
        response = self.client.post(f"{BASE}/submissions/{draft.data['id']}/submit/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
        self.assertEqual(Task.objects.get(pk=created.data["id"]).status, Task.Status.IN_PROGRESS)

    def test_reviewer_reassignment_revokes_previous_reviewer_and_notifies(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        with self.captureOnCommitCallbacks(execute=True):
            moved = self.client.post(
                f"{BASE}/tasks/{task_id}/reviewer/", {"reviewer_membership_id": self.reviewer2_m.pk}, format="json",
            )
        self.assertEqual(moved.status_code, status.HTTP_200_OK, moved.data)
        self.assertEqual(moved.data["reviewer_membership_id"], self.reviewer2_m.pk)
        self.assertEqual(moved.data["reviewer_name"], self.reviewer2.email)
        self.assertTrue(Notification.objects.filter(
            recipient=self.reviewer2, event_type="project_management.reviewer.reassigned",
        ).exists())
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_403_FORBIDDEN)
        self.act_as(self.reviewer2, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_200_OK)

    def test_stale_and_duplicate_decisions_are_rejected(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=7).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_200_OK)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(TaskSubmissionReview.objects.filter(submission_id=submission["id"]).count(), 1)

    def test_suspended_reviewer_cannot_decide_and_work_stays_in_review(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        CompanyMembership.objects.filter(pk=self.manager_m.pk).update(status=CompanyMembership.Status.SUSPENDED)
        self.act_as(self.manager, self.company)
        self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)

    def test_direct_completion_and_cancel_bypasses_are_blocked(self):
        task_id = self.create_task()
        self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        patched = self.client.patch(f"{BASE}/tasks/{task_id}/", {"status": "completed"}, format="json")
        self.assertEqual(patched.status_code, status.HTTP_400_BAD_REQUEST)
        cancelled = self.client.post(f"{BASE}/tasks/{task_id}/cancel/")
        self.assertEqual(cancelled.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Task.objects.get(pk=task_id).status, Task.Status.IN_REVIEW)

    def test_notifications_are_delivered_only_after_commit(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            self.assertEqual(self.decide(submission["id"], "approved", version=1).status_code, status.HTTP_200_OK)
        self.assertFalse(Notification.objects.filter(recipient=self.employee, event_type="project_management.submission.approved").exists())
        for callback in callbacks:
            callback()
        self.assertEqual(Notification.objects.filter(recipient=self.employee, event_type="project_management.submission.approved").count(), 1)

    def test_comments_are_authorized_company_scoped_and_validated(self):
        task_id = self.create_task()
        self.act_as(self.employee, self.company)
        self.assertEqual(self.client.post(f"{BASE}/tasks/{task_id}/comments/", {"body": "   "}, format="json").status_code, status.HTTP_400_BAD_REQUEST)
        created = self.client.post(f"{BASE}/tasks/{task_id}/comments/", {"body": "Started on the design."}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.act_as(self.manager, self.company)
        listed = self.client.get(f"{BASE}/tasks/{task_id}/comments/")
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual(listed.data[0]["body"], "Started on the design.")
        self.assertTrue(listed.data[0]["author_name"])
        self.act_as(self.outsider, self.company)
        self.assertEqual(self.client.get(f"{BASE}/tasks/{task_id}/comments/").status_code, status.HTTP_403_FORBIDDEN)
        self.grant(self.other_m, "project_management.comments.view")
        self.grant(self.other_m, "project_management.tasks.view_all")
        self.act_as(self.other_user, self.other_company)
        self.assertEqual(self.client.get(f"{BASE}/tasks/{task_id}/comments/").status_code, status.HTTP_404_NOT_FOUND)

    def test_comment_files_can_be_opened_only_by_task_comment_viewers(self):
        task_id = self.create_task()
        field = TaskCommentAttachment._meta.get_field("file")
        original_storage = field.storage
        with tempfile.TemporaryDirectory() as directory:
            field.storage = PrivateEvidenceStorage(location=directory)
            try:
                self.act_as(self.employee, self.company)
                created = self.client.post(
                    f"{BASE}/tasks/{task_id}/comments/",
                    {"body": "", "files": SimpleUploadedFile("note.txt", b"Design notes", content_type="text/plain")},
                    format="multipart",
                )
                self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
                attachment = created.data["attachments"][0]
                self.assertNotIn("scan_status", attachment)
                self.assertEqual(attachment["download_url"], f"{BASE}/comment-attachments/{attachment['id']}/download/")
                url = f"{BASE}/comment-attachments/{attachment['id']}/download/"
                downloaded = self.client.get(url)
                self.assertEqual(downloaded.status_code, status.HTTP_200_OK)
                self.assertEqual(b"".join(downloaded.streaming_content), b"Design notes")
                self.act_as(self.manager, self.company)
                listed = self.client.get(f"{BASE}/tasks/{task_id}/comments/")
                self.assertEqual(listed.data[0]["attachments"][0]["original_filename"], "note.txt")
                self.act_as(self.outsider, self.company)
                self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)
                self.grant(self.other_m, "project_management.comments.view")
                self.grant(self.other_m, "project_management.tasks.view_all")
                self.act_as(self.other_user, self.other_company)
                self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
            finally:
                field.storage = original_storage

    def test_activity_timeline_records_assignment_submission_review_and_comments(self):
        task_id = self.create_task()
        submission = self.start_and_submit(task_id)
        self.act_as(self.manager, self.company)
        self.decide(submission["id"], "changes_requested", version=1, feedback="Add the rollback plan.")
        timeline = self.client.get(f"{BASE}/tasks/{task_id}/activity/")
        self.assertEqual(timeline.status_code, status.HTTP_200_OK, timeline.data)
        actions = [entry["action"] for entry in timeline.data]
        self.assertIn("submission.submitted", actions)
        self.assertIn("submission.changes_requested", actions)
        self.assertIn("policy.task_assigned", actions)
        self.assertEqual(
            [entry["timestamp"] for entry in timeline.data],
            sorted(entry["timestamp"] for entry in timeline.data),
        )

    def test_disabled_module_blocks_review_endpoints(self):
        CompanyModule.objects.filter(company=self.company, module_key="project_management").update(is_enabled=False)
        self.act_as(self.manager, self.company)
        self.assertEqual(self.client.get(f"{BASE}/task-reviews/").status_code, status.HTTP_403_FORBIDDEN)
