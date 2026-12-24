import struct
import tempfile
import zlib

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_project_management.models import (
    Project, ProjectManagementAuditEvent, Task, TaskSubmission,
    TaskSubmissionAttachment, TaskSubmissionPolicy,
)
from pulse_plugin_project_management.storage import PrivateEvidenceStorage



def png_fixture():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


class SubmissionPolicyAndWorkflowTests(APITestCase):
    def setUp(self):
        evidence_dir = tempfile.TemporaryDirectory()
        self.addCleanup(evidence_dir.cleanup)
        file_field = TaskSubmissionAttachment._meta.get_field("file")
        original_storage = file_field.storage
        file_field.storage = PrivateEvidenceStorage(location=evidence_dir.name)
        self.addCleanup(setattr, file_field, "storage", original_storage)
        self.company = self.create_company("Policy One")
        self.other_company = self.create_company("Policy Two")
        self.manager = User.objects.create_user(email="policy-manager@test.invalid", password="secret")
        self.employee = User.objects.create_user(email="policy-employee@test.invalid", password="secret")
        self.other_user = User.objects.create_user(email="policy-other@test.invalid", password="secret")
        self.manager_membership = self.membership(self.manager, self.company, CompanyMembership.Role.OWNER)
        self.employee_membership = self.membership(self.employee, self.company)
        self.other_membership = self.membership(self.other_user, self.other_company, CompanyMembership.Role.OWNER)
        ModuleCatalog.objects.create(key="project_management", name="Project Management", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True)
        for company in (self.company, self.other_company):
            CompanyModule.objects.create(company=company, module_key="project_management", status=CompanyModule.Status.INSTALLED, is_enabled=True)
        self.grant(self.employee_membership, "project_management.tasks.view_own")
        self.grant(self.employee_membership, "project_management.tasks.update_own_status")
        self.grant(self.employee_membership, "project_management.submissions.create")
        self.grant(self.employee_membership, "project_management.submissions.view_own")
        self.grant(self.employee_membership, "project_management.attachments.upload")
        self.grant(self.employee_membership, "project_management.attachments.view")
        self.grant(self.employee_membership, "project_management.attachments.download")
        self.grant(self.employee_membership, "project_management.attachments.remove_draft")
        for codename in (
            "project_management.projects.manage_assigned",
            "project_management.tasks.create",
            "project_management.tasks.assign",
            "project_management.tasks.update",
            "project_management.policies.view",
            "project_management.policies.create",
            "project_management.policies.update",
            "project_management.policies.deactivate",
            "project_management.policies.assign",
            "project_management.submissions.review",
        ):
            self.grant(self.manager_membership, codename)
        self.project = Project.objects.create(
            company=self.company, code="PRJ-POLICY", name="Policy Test Project",
            status=Project.Status.ACTIVE, manager=self.manager_membership,
            manager_membership_id_snapshot=self.manager_membership.pk,
        )
        from pulse_plugin_project_management.repositories import add_project_member

        add_project_member(project=self.project, membership=self.manager_membership, actor=self.manager)
        add_project_member(project=self.project, membership=self.employee_membership, actor=self.manager)
        self.client.force_authenticate(user=self.manager, token={"company_id": self.company.pk})

    def create_company(self, name):
        return Company.objects.create(
            name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@test.invalid",
            phone="+911234567890", address_line_1="1 Test Road", city="Kannur",
            state="Kerala", postal_code="670001", country="India", status=Company.Status.ACTIVE,
        )

    def membership(self, user, company, role=CompanyMembership.Role.MEMBER):
        return CompanyMembership.objects.create(user=user, company=company, role=role, status=CompanyMembership.Status.ACTIVE)

    def grant(self, membership, codename):
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={"name": codename, "module_key": "project_management", "source": Permission.Source.PLUGIN, "is_active": True},
        )
        role, _ = CompanyRole.objects.get_or_create(
            company=membership.company, slug=f"submission-{membership.pk}",
            defaults={"name": f"Submission role {membership.pk}"},
        )
        MembershipRole.objects.get_or_create(membership=membership, role=role)
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def policy_payload(self, **overrides):
        return {
            "name": "Software Development", "description": "Submit implementation evidence.",
            "is_active": True, "is_company_default": False,
            "allowed_evidence_types": ["description", "external_link"],
            "required_evidence_types": ["description", "external_link"],
            "requirement_groups": [], "minimum_description_length": 12,
            "maximum_attachment_count": 10, "maximum_image_size_bytes": 25 * 1024 * 1024,
            "maximum_document_size_bytes": 25 * 1024 * 1024, "maximum_video_size_bytes": 100 * 1024 * 1024,
            "review_required": True, "reviewer_rule": "project_manager",
            **overrides,
        }

    def create_policy(self, **overrides):
        response = self.client.post(
            "/api/plugins/project-management/submission-policies/",
            self.policy_payload(**overrides), format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return response.data

    def create_task(self, *, policy_id=None):
        payload = {"title": "Prepare rollout", "assignee_membership_id": self.employee_membership.pk}
        if policy_id is not None:
            payload["submission_policy_id"] = policy_id
        response = self.client.post(
            f"/api/plugins/project-management/projects/{self.project.pk}/tasks/",
            payload, format="json",
        )
        return response

    def start_and_draft(self, task_id):
        self.client.force_authenticate(user=self.employee, token={"company_id": self.company.pk})
        started = self.client.post(f"/api/plugins/project-management/tasks/{task_id}/start/")
        self.assertEqual(started.status_code, status.HTTP_200_OK, started.data)
        draft = self.client.post(f"/api/plugins/project-management/tasks/{task_id}/submissions/")
        self.assertEqual(draft.status_code, status.HTTP_201_CREATED, draft.data)
        return draft.data

    def test_policy_creation_default_resolution_and_immutable_task_snapshot(self):
        policy = self.create_policy(is_company_default=True)
        created = self.create_task()
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        task = Task.objects.get(pk=created.data["id"])
        self.assertEqual(task.submission_policy_id, policy["id"])
        self.assertEqual(task.submission_policy_snapshot["source"], "company")
        self.assertEqual(task.submission_policy_snapshot["minimum_description_length"], 12)
        self.client.patch(
            f"/api/plugins/project-management/submission-policies/{policy['id']}/",
            {"minimum_description_length": 40}, format="json",
        )
        task.refresh_from_db()
        self.assertEqual(task.submission_policy_snapshot["minimum_description_length"], 12)
        self.assertTrue(ProjectManagementAuditEvent.objects.filter(event_type="policy.task_assigned", target_id=str(task.pk)).exists())

    def test_project_and_task_policies_take_precedence_over_company_default(self):
        self.grant(self.manager_membership, "project_management.projects.view_all")
        company_policy = self.create_policy(name="Company", is_company_default=True)
        project_policy = self.create_policy(name="Project")
        task_policy = self.create_policy(name="Task")
        assigned = self.client.post(
            f"/api/plugins/project-management/projects/{self.project.pk}/submission-policy/",
            {"policy_id": project_policy["id"]}, format="json",
        )
        self.assertEqual(assigned.status_code, status.HTTP_200_OK, assigned.data)
        project_task = self.create_task()
        self.assertEqual(project_task.status_code, status.HTTP_201_CREATED, project_task.data)
        self.assertEqual(project_task.data["submission_policy_id"], project_policy["id"])
        self.assertEqual(project_task.data["submission_policy_snapshot"]["source"], "project")
        overridden = self.create_task(policy_id=task_policy["id"])
        self.assertEqual(overridden.status_code, status.HTTP_201_CREATED, overridden.data)
        self.assertEqual(overridden.data["submission_policy_id"], task_policy["id"])
        self.assertEqual(overridden.data["submission_policy_snapshot"]["source"], "task")
        self.assertNotEqual(company_policy["id"], project_policy["id"])

    def test_aggregate_attachment_limit_is_enforced_across_uploads(self):
        self.create_policy(
            is_company_default=True,
            allowed_evidence_types=["description", "image"],
            required_evidence_types=["description"],
        )
        task = self.create_task()
        self.assertEqual(task.status_code, status.HTTP_201_CREATED, task.data)
        draft = self.start_and_draft(task.data["id"])
        content = png_fixture()
        url = f"/api/plugins/project-management/submissions/{draft['id']}/attachments/"
        with override_settings(PROJECT_MANAGEMENT_UPLOAD_MAX_SUBMISSION_BYTES=len(content) * 2 - 1):
            first = self.client.post(url, {"evidence_type": "image", "file": SimpleUploadedFile("one.png", content, content_type="image/png")}, format="multipart")
            self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
            second = self.client.post(url, {"evidence_type": "image", "file": SimpleUploadedFile("two.png", content, content_type="image/png")}, format="multipart")
            self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST, second.data)
        attachment = TaskSubmissionAttachment.objects.get(submission_id=draft["id"])
        self.addCleanup(lambda: attachment.file.storage.delete(attachment.file.name))
        self.assertEqual(TaskSubmissionAttachment.objects.filter(submission_id=draft["id"]).count(), 1)

    def test_per_file_and_attachment_count_limits_are_enforced(self):
        self.create_policy(
            is_company_default=True,
            allowed_evidence_types=["description", "image"],
            required_evidence_types=["description"],
            maximum_attachment_count=1,
            maximum_image_size_bytes=len(png_fixture()) - 1,
        )
        task = self.create_task()
        self.assertEqual(task.status_code, status.HTTP_201_CREATED, task.data)
        draft = self.start_and_draft(task.data["id"])
        url = f"/api/plugins/project-management/submissions/{draft['id']}/attachments/"
        content = png_fixture()
        too_large = self.client.post(url, {"evidence_type": "image", "file": SimpleUploadedFile("large.png", content)}, format="multipart")
        self.assertEqual(too_large.status_code, status.HTTP_400_BAD_REQUEST, too_large.data)
        submission = TaskSubmission.objects.get(pk=draft["id"])
        submission.policy_snapshot["maximum_file_size_bytes"]["image"] = len(content)
        submission.save(update_fields=["policy_snapshot"])
        first = self.client.post(url, {"evidence_type": "image", "file": SimpleUploadedFile("one.png", content)}, format="multipart")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED, first.data)
        second = self.client.post(url, {"evidence_type": "image", "file": SimpleUploadedFile("two.png", content)}, format="multipart")
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST, second.data)
        attachment = TaskSubmissionAttachment.objects.get(submission_id=draft["id"])
        self.addCleanup(lambda: attachment.file.storage.delete(attachment.file.name))
        self.assertEqual(TaskSubmissionAttachment.objects.filter(submission_id=draft["id"]).count(), 1)

    def test_review_required_policy_rejects_missing_project_manager_reviewer(self):
        policy = self.create_policy(is_company_default=True)
        self.grant(self.manager_membership, "project_management.projects.manage_all")
        self.project.manager = None
        self.project.manager_membership_id_snapshot = None
        self.project.save(update_fields=["manager", "manager_membership_id_snapshot"])

        response = self.create_task(policy_id=policy["id"])

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.data)
        self.assertIn("reviewer_membership_id", response.data)
        self.assertFalse(Task.objects.filter(project=self.project).exists())

    def test_invalid_alternative_requirements_are_rejected(self):
        response = self.client.post(
            "/api/plugins/project-management/submission-policies/",
            self.policy_payload(requirement_groups=[{"types": ["image", "document"], "minimum": 1}]),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("requirement_groups", response.data)

    def test_policy_and_project_assignment_are_company_scoped(self):
        policy = self.create_policy()
        self.client.force_authenticate(user=self.other_user, token={"company_id": self.other_company.pk})
        response = self.client.post(
            "/api/plugins/project-management/submission-policies/default/",
            {"policy_id": policy["id"]}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(TaskSubmissionPolicy.objects.filter(company=self.other_company).count(), 0)

    def test_one_company_default_and_inactive_policy_assignment_rules(self):
        first = self.create_policy(name="First", is_company_default=True)
        second = self.create_policy(name="Second", is_company_default=True)
        self.assertEqual(TaskSubmissionPolicy.objects.filter(company=self.company, is_active=True, is_company_default=True).count(), 1)
        self.assertFalse(TaskSubmissionPolicy.objects.get(pk=first["id"]).is_company_default)
        self.client.post(f"/api/plugins/project-management/submission-policies/{second['id']}/deactivate/")
        task_response = self.create_task(policy_id=second["id"])
        self.assertEqual(task_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_draft_requires_evidence_and_submitted_version_is_immutable(self):
        policy = self.create_policy(is_company_default=True)
        task = self.create_task()
        self.assertEqual(task.status_code, status.HTTP_201_CREATED, task.data)
        draft = self.start_and_draft(task.data["id"])
        empty = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/submit/")
        self.assertEqual(empty.status_code, status.HTTP_400_BAD_REQUEST)
        saved = self.client.patch(
            f"/api/plugins/project-management/submissions/{draft['id']}/",
            {"description": "Implemented and validated the feature."}, format="json",
        )
        self.assertEqual(saved.status_code, status.HTTP_200_OK, saved.data)
        http_link = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/links/", {"url": "http://example.test/work"}, format="json")
        self.assertEqual(http_link.status_code, status.HTTP_400_BAD_REQUEST)
        link = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/links/", {"url": "https://example.test/work"}, format="json")
        self.assertEqual(link.status_code, status.HTTP_201_CREATED, link.data)
        response = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/submit/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["status"], "submitted")
        self.assertEqual(Task.objects.get(pk=task.data["id"]).status, Task.Status.IN_REVIEW)
        mutation = self.client.patch(f"/api/plugins/project-management/submissions/{draft['id']}/", {"description": "Changed"}, format="json")
        self.assertEqual(mutation.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(TaskSubmission.objects.get(pk=draft["id"]).description, "Implemented and validated the feature.")

    def test_alternative_image_requirement_and_content_validation(self):
        policy = self.create_policy(
            name="Design Work", is_company_default=True,
            allowed_evidence_types=["description", "image", "document"],
            required_evidence_types=["description"],
            requirement_groups=[{"types": ["image", "document"], "minimum": 1}],
        )
        task = self.create_task()
        draft = self.start_and_draft(task.data["id"])
        self.client.patch(f"/api/plugins/project-management/submissions/{draft['id']}/", {"description": "Design prototype and checks."}, format="json")
        invalid = SimpleUploadedFile("fake.png", b"not a png", content_type="image/png")
        bad_upload = self.client.post(
            f"/api/plugins/project-management/submissions/{draft['id']}/attachments/",
            {"evidence_type": "image", "file": invalid}, format="multipart",
        )
        self.assertEqual(bad_upload.status_code, status.HTTP_400_BAD_REQUEST)
        forbidden = SimpleUploadedFile("payload.exe", b"MZ executable", content_type="image/png")
        unsupported = self.client.post(
            f"/api/plugins/project-management/submissions/{draft['id']}/attachments/",
            {"evidence_type": "image", "file": forbidden}, format="multipart",
        )
        self.assertEqual(unsupported.status_code, status.HTTP_400_BAD_REQUEST)
        image = SimpleUploadedFile("../design.png", png_fixture(), content_type="application/octet-stream")
        uploaded = self.client.post(
            f"/api/plugins/project-management/submissions/{draft['id']}/attachments/",
            {"evidence_type": "image", "file": image}, format="multipart",
        )
        self.assertEqual(uploaded.status_code, status.HTTP_201_CREATED, uploaded.data)
        stored = TaskSubmissionAttachment.objects.get(pk=uploaded.data["attachments"][0]["id"])
        self.assertNotIn("..", stored.file.name)
        self.assertEqual(stored.validated_content_type, "image/png")
        downloaded = self.client.get(f"/api/plugins/project-management/attachments/{stored.pk}/download/")
        self.assertEqual(downloaded.status_code, status.HTTP_200_OK)
        self.assertEqual(b"".join(downloaded.streaming_content), png_fixture())
        self.assertEqual(downloaded["X-Content-Type-Options"], "nosniff")
        with self.assertRaises(ValueError):
            _ = stored.file.url
        self.addCleanup(lambda: stored.file.storage.delete(stored.file.name))
        response = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/submit/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(Task.objects.get(pk=task.data["id"]).status, Task.Status.IN_REVIEW)

    def test_review_free_policy_completes_only_after_valid_submission(self):
        policy = self.create_policy(
            name="Internal Work", is_company_default=True,
            allowed_evidence_types=["description"], required_evidence_types=["description"],
            review_required=False, minimum_description_length=5,
        )
        task = self.create_task()
        draft = self.start_and_draft(task.data["id"])
        self.client.patch(f"/api/plugins/project-management/submissions/{draft['id']}/", {"description": "Finished."}, format="json")
        response = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/submit/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(Task.objects.get(pk=task.data["id"]).status, Task.Status.COMPLETED)

    def test_direct_completion_and_cross_company_download_are_blocked(self):
        policy = self.create_policy(
            name="Design Work", is_company_default=True,
            allowed_evidence_types=["description", "image"], required_evidence_types=["description"],
            requirement_groups=[{"types": ["image"], "minimum": 1}],
        )
        task = self.create_task()
        direct = self.client.patch(f"/api/plugins/project-management/tasks/{task.data['id']}/", {"status": "completed"}, format="json")
        self.assertEqual(direct.status_code, status.HTTP_400_BAD_REQUEST)
        draft = self.start_and_draft(task.data["id"])
        self.client.patch(f"/api/plugins/project-management/submissions/{draft['id']}/", {"description": "Design evidence."}, format="json")
        image = SimpleUploadedFile("design.png", png_fixture(), content_type="image/png")
        uploaded = self.client.post(f"/api/plugins/project-management/submissions/{draft['id']}/attachments/", {"evidence_type": "image", "file": image}, format="multipart")
        self.assertEqual(uploaded.status_code, status.HTTP_201_CREATED, uploaded.data)
        attachment_id = uploaded.data["attachments"][0]["id"]
        attachment = TaskSubmissionAttachment.objects.get(pk=attachment_id)
        self.addCleanup(lambda: attachment.file.storage.delete(attachment.file.name))
        viewer = User.objects.create_user(email="policy-viewer@test.invalid", password="secret")
        viewer_membership = self.membership(viewer, self.company)
        for permission in (
            "project_management.submissions.view_own",
            "project_management.attachments.view",
            "project_management.attachments.download",
        ):
            self.grant(viewer_membership, permission)
        self.client.force_authenticate(user=viewer, token={"company_id": self.company.pk})
        unauthorized = self.client.get(f"/api/plugins/project-management/attachments/{attachment_id}/download/")
        self.assertEqual(unauthorized.status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.other_user, token={"company_id": self.other_company.pk})
        response = self.client.get(f"/api/plugins/project-management/attachments/{attachment_id}/download/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(TaskSubmissionAttachment.objects.filter(pk=attachment_id).count(), 1)
