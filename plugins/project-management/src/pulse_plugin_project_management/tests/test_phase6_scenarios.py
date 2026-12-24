"""Combined final acceptance paths using the public API and real service state."""

import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from pulse_plugin_project_management.evidence import policy_size_limits
from pulse_plugin_project_management.models import Project, Task, TaskSubmission, TaskSubmissionAttachment, TaskSubmissionReview
from pulse_plugin_project_management.services import submissions as submission_service
from pulse_plugin_project_management.storage import PrivateEvidenceStorage

from .support import API, enable_project_management, grant, make_company, make_membership, make_user


class ScenarioBase(APITestCase):
    def setUp(self):
        self.company = make_company("Phase 6 Scenario Co")
        enable_project_management(self.company)
        self.manager_user = make_user("phase6-manager@test.invalid")
        self.employee_user = make_user("phase6-employee@test.invalid")
        self.manager = make_membership(self.manager_user, self.company)
        self.employee = make_membership(self.employee_user, self.company)
        grant(self.manager, "projects.create", "projects.view_all", "projects.manage_all", "projects.change_status",
              "projects.complete", "members.manage", "members.view", "tasks.create", "tasks.assign", "tasks.view_all",
              "submissions.view_all", "submissions.review")
        grant(self.employee, "tasks.view_own", "tasks.update_own_status", "submissions.create", "submissions.view_own",
              "attachments.upload", "attachments.view", "attachments.download", "attachments.remove_draft")

    def as_user(self, user):
        self.client.force_authenticate(user=user, token={"company_id": self.company.pk})

    def create_project_and_task(self):
        self.as_user(self.manager_user)
        created = self.client.post(API + "projects/", {
            "name": "Complete acceptance project", "project_type": "internal",
            "manager_membership_id": self.manager.pk,
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        project_id = created.data["id"]
        active = self.client.post(API + f"projects/{project_id}/status/", {"status": "active"}, format="json")
        self.assertEqual(active.status_code, 200, active.data)
        member = self.client.post(API + f"projects/{project_id}/members/", {"membership_id": self.employee.pk}, format="json")
        self.assertEqual(member.status_code, 201, member.data)
        task = self.client.post(API + f"projects/{project_id}/tasks/", {
            "title": "Deliver acceptance evidence", "assignee_membership_id": self.employee.pk,
        }, format="json")
        self.assertEqual(task.status_code, 201, task.data)
        return Project.objects.get(pk=project_id), Task.objects.get(pk=task.data["id"])

    def start_and_draft(self, task, *, description=True):
        self.as_user(self.employee_user)
        started = self.client.post(API + f"tasks/{task.pk}/start/")
        self.assertEqual(started.status_code, 200, started.data)
        draft = self.client.post(API + f"tasks/{task.pk}/submissions/")
        self.assertIn(draft.status_code, (200, 201), draft.data)
        if description:
            updated = self.client.patch(API + f"submissions/{draft.data['id']}/", {
                "description": "Completed the assigned work and checked the result.",
            }, format="json")
            self.assertEqual(updated.status_code, 200, updated.data)
        return TaskSubmission.objects.get(pk=draft.data["id"])

    def document_policy(self):
        return {
            "policy_id": None, "version": 1, "name": "Document acceptance",
            "allowed_evidence_types": ["document"], "required_evidence_types": ["document"],
            "requirement_groups": [], "minimum_description_length": 0,
            "maximum_attachment_count": 10, "maximum_file_size_bytes": policy_size_limits(),
            "review_required": True, "reviewer_rule": "project_manager",
        }

    def private_storage(self):
        evidence_dir = tempfile.TemporaryDirectory()
        self.addCleanup(evidence_dir.cleanup)
        field = TaskSubmissionAttachment._meta.get_field("file")
        old_storage = field.storage
        field.storage = PrivateEvidenceStorage(location=evidence_dir.name)
        self.addCleanup(setattr, field, "storage", old_storage)


class CompleteProjectScenario(ScenarioBase):
    def test_creation_assignment_execution_review_and_completion(self):
        project, task = self.create_project_and_task()
        draft = self.start_and_draft(task)
        self.as_user(self.employee_user)
        self.assertEqual(self.client.post(API + f"projects/{project.pk}/complete/").status_code, 403)
        submitted = self.client.post(API + f"submissions/{draft.pk}/submit/")
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.as_user(self.manager_user)
        reviewed = self.client.post(API + f"submissions/{draft.pk}/review/", {
            "decision": "approved", "version": draft.version,
        }, format="json")
        self.assertEqual(reviewed.status_code, 200, reviewed.data)
        completed = self.client.post(API + f"projects/{project.pk}/complete/")
        self.assertEqual(completed.status_code, 200, completed.data)
        task.refresh_from_db()
        project.refresh_from_db()
        self.assertEqual(task.assignee_id, self.employee.pk)
        self.assertEqual(task.status, Task.Status.COMPLETED)
        self.assertEqual(project.status, Project.Status.COMPLETED)
        self.assertTrue(TaskSubmissionReview.objects.filter(submission=draft, decision="approved").exists())


class EvidenceWorkflowScenario(ScenarioBase):
    def test_upload_download_submit_and_remove_draft_attachment(self):
        self.private_storage()
        _, task = self.create_project_and_task()
        Task.objects.filter(pk=task.pk).update(
            submission_policy_snapshot=self.document_policy(),
            reviewer=self.manager,
            reviewer_membership_id_snapshot=self.manager.pk,
        )
        draft = self.start_and_draft(task, description=False)
        attachment = submission_service.add_attachment(
            company=self.company, actor=self.employee_user, membership=self.employee,
            submission_id=draft.pk, evidence_type="document",
            upload=SimpleUploadedFile("evidence.txt", b"Harmless acceptance document.\n"),
        )
        downloaded = self.client.get(API + f"attachments/{attachment.pk}/download/")
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(b"".join(downloaded.streaming_content), b"Harmless acceptance document.\n")
        unwanted = submission_service.add_attachment(
            company=self.company, actor=self.employee_user, membership=self.employee,
            submission_id=draft.pk, evidence_type="document",
            upload=SimpleUploadedFile("unwanted.txt", b"Temporary document.\n"),
        )
        stored_name = unwanted.file.name
        with self.captureOnCommitCallbacks(execute=True):
            submission_service.remove_attachment(
                company=self.company, actor=self.employee_user,
                membership=self.employee, attachment_id=unwanted.pk,
            )
        self.assertFalse(TaskSubmissionAttachment.objects.filter(pk=unwanted.pk).exists())
        self.assertFalse(unwanted.file.storage.exists(stored_name))
        submitted = self.client.post(API + f"submissions/{draft.pk}/submit/")
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.as_user(self.manager_user)
        reviewed = self.client.post(API + f"submissions/{draft.pk}/review/", {
            "decision": "approved", "version": draft.version,
        }, format="json")
        self.assertEqual(reviewed.status_code, 200, reviewed.data)
