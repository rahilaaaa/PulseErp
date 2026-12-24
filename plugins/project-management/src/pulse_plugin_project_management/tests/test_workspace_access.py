"""Workspace authorization characterization (acceptance A1-A5, C1)."""
from rest_framework.test import APITestCase

from apps.memberships.models import CompanyMembership

from ..models import Task, TaskComment, TaskCommentAttachment
from .support import (
    API, add_member, add_pending_submission, add_review, disable_project_management,
    enable_project_management, grant, make_company, make_membership, make_project, make_task, make_user,
)


class WorkspaceFixture(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = make_company("Access")
        enable_project_management(cls.company)
        cls.manager = cls.member("manager")
        cls.employee = cls.member("employee")
        cls.reviewer = cls.member("reviewer")
        cls.outsider = cls.member("outsider")
        cls.project = make_project(cls.company, cls.manager, code="AC")
        add_member(cls.project, cls.employee, cls.manager.user)
        add_member(cls.project, cls.reviewer, cls.manager.user)
        cls.other_project = make_project(cls.company, cls.outsider, code="OT")
        cls.task = make_task(cls.project, cls.employee, title="Visible work")

    @classmethod
    def member(cls, name, company=None):
        return make_membership(make_user(f"{name}@{(company or cls.company).name.lower()}.test"), company or cls.company)

    def url(self, path="", task=None):
        return API + f"tasks/{(task or self.task).pk}/workspace/" + path

    def login(self, membership):
        self.client.force_authenticate(user=membership.user, token={"company_id": membership.company_id})

    def get(self, membership, path="", task=None, **params):
        self.login(membership)
        return self.client.get(self.url(path, task), params)


class TaskVisibilityTests(WorkspaceFixture):
    def test_each_read_grant_resolves_only_its_scope(self):
        own = make_task(self.other_project, self.employee, title="Own elsewhere")
        unrelated = make_task(self.other_project, self.outsider, title="Unrelated")
        grant(self.employee, "tasks.view_own")
        self.assertEqual(self.get(self.employee).status_code, 200)
        self.assertEqual(self.get(self.employee, task=own).status_code, 200)
        self.assertEqual(self.get(self.employee, task=unrelated).status_code, 404)
        grant(self.reviewer, "tasks.view_project")
        self.assertEqual(self.get(self.reviewer).status_code, 200)
        self.assertEqual(self.get(self.reviewer, task=unrelated).status_code, 404)
        grant(self.outsider, "tasks.view_all")
        self.assertEqual(self.get(self.outsider).status_code, 200)

    def test_project_management_alone_does_not_grant_visibility(self):
        grant(self.outsider, "projects.manage_all", "projects.view_all")
        self.assertEqual(self.get(self.outsider).status_code, 403)

    def test_denials_for_company_membership_and_module(self):
        grant(self.employee, "tasks.view_all")
        other = make_company("Elsewhere")
        enable_project_management(other)
        foreign = self.member("foreign", other)
        grant(foreign, "tasks.view_all")
        self.assertEqual(self.get(foreign).status_code, 404)
        disable_project_management(self.company)
        self.assertEqual(self.get(self.employee).status_code, 403)
        enable_project_management(self.company)
        CompanyMembership.objects.filter(pk=self.employee.pk).update(status=CompanyMembership.Status.SUSPENDED)
        self.assertEqual(self.get(self.employee).status_code, 403)

    def test_hidden_sections_issue_no_data(self):
        grant(self.employee, "tasks.view_own")
        data = self.get(self.employee).data
        for key in ("latest", "decision", "recent"):
            self.assertNotIn(key, data)
        self.assertFalse(any(data["actions"][key] for key in ("submissions", "comments", "activity", "edit")))
        for path in ("submissions/", "reviews/", "comments/", "activity/", "people/"):
            self.assertEqual(self.get(self.employee, path).status_code, 403, path)


class ActionGrantTests(WorkspaceFixture):
    def actions(self, membership):
        response = self.get(membership)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data["actions"]

    def test_update_needs_management_scope(self):
        grant(self.reviewer, "tasks.view_project", "tasks.update")
        self.assertFalse(self.actions(self.reviewer)["edit"])
        grant(self.manager, "tasks.view_project", "tasks.update", "projects.manage_assigned")
        self.assertTrue(self.actions(self.manager)["edit"])

    def test_assign_and_reassign_are_distinct(self):
        grant(self.manager, "tasks.view_project", "projects.manage_assigned", "projects.view_own",
              "members.view", "tasks.assign")
        actions = self.actions(self.manager)
        self.assertTrue(actions["reviewer"])
        self.assertFalse(actions["assignee"])
        self.assertEqual(self.get(self.manager, "people/", field="assignee").status_code, 403)
        grant(self.manager, "tasks.reassign")
        self.assertTrue(self.actions(self.manager)["assignee"])

    def test_missing_directory_rights_reveal_no_candidates(self):
        grant(self.manager, "tasks.view_project", "projects.manage_assigned", "tasks.reassign", "tasks.assign")
        actions = self.actions(self.manager)
        self.assertFalse(actions["directory"] or actions["assignee"] or actions["reviewer"])
        for field in ("assignee", "reviewer", "policy"):
            self.assertEqual(self.get(self.manager, "people/", field=field).status_code, 403)

    def test_reviewer_candidates_need_review_grant_and_exclude_subject(self):
        grant(self.manager, "tasks.view_project", "projects.manage_assigned", "projects.view_own",
              "members.view", "tasks.assign", "submissions.review")
        grant(self.reviewer, "submissions.review")
        grant(self.employee, "submissions.review")
        ids = [row["id"] for row in self.get(self.manager, "people/", field="reviewer").data["results"]]
        self.assertIn(self.reviewer.pk, ids)
        self.assertNotIn(self.employee.pk, ids)
        self.assertNotIn(self.outsider.pk, ids)

    def test_start_only_for_assignee(self):
        grant(self.employee, "tasks.view_own", "tasks.update_own_status")
        grant(self.manager, "tasks.view_project", "tasks.update_own_status")
        self.assertTrue(self.actions(self.employee)["start"])
        self.assertFalse(self.actions(self.manager)["start"])


class SubmissionAccessTests(WorkspaceFixture):
    def setUp(self):
        self.task.status = Task.Status.IN_PROGRESS
        self.task.save(update_fields=["status"])
        self.version = add_review(self.task, "changes_requested", reviewer=self.reviewer)

    def test_create_only_writer_can_work_without_listing(self):
        grant(self.employee, "tasks.view_own", "submissions.create")
        actions = self.get(self.employee).data["actions"]
        self.assertTrue(actions["work"] and actions["submit"])
        self.assertFalse(actions["submissions"])
        self.assertEqual(self.get(self.employee, "submissions/").status_code, 403)
        self.assertEqual(self.get(self.employee, f"submissions/{self.version.pk}/").status_code, 403)

    def test_list_only_reader_has_no_editing_authority(self):
        grant(self.employee, "tasks.view_own", "submissions.view_own")
        data = self.get(self.employee).data
        self.assertFalse(data["actions"]["work"])
        self.assertEqual(data["latest"]["id"], self.version.pk)

    def test_own_reads_follow_subject_and_project_reads_follow_scope(self):
        grant(self.outsider, "tasks.view_all", "submissions.view_own")
        self.assertEqual(self.get(self.outsider, "submissions/").data["count"], 0)
        grant(self.outsider, "submissions.view_project")
        self.assertEqual(self.get(self.outsider, "submissions/").data["count"], 0)
        grant(self.reviewer, "tasks.view_project", "submissions.view_project")
        self.assertEqual(self.get(self.reviewer, "submissions/").data["count"], 1)

    def test_unassigned_reviewer_cannot_read_detail(self):
        grant(self.outsider, "tasks.view_all", "submissions.review")
        self.assertEqual(self.get(self.outsider, f"submissions/{self.version.pk}/").status_code, 404)
        grant(self.reviewer, "tasks.view_project", "submissions.review")
        self.assertEqual(self.get(self.reviewer, f"submissions/{self.version.pk}/").status_code, 200)
        self.assertEqual(self.get(self.reviewer, "reviews/").status_code, 403)

    def test_file_metadata_requires_attachment_view(self):
        grant(self.reviewer, "tasks.view_project", "submissions.view_project")
        self.assertNotIn("files", self.get(self.reviewer, "submissions/").data["results"][0])
        grant(self.reviewer, "attachments.view")
        self.assertEqual(self.get(self.reviewer, "submissions/").data["results"][0]["files"], 0)

    def test_pending_target_requires_effective_eligibility(self):
        self.task.status = Task.Status.IN_REVIEW
        self.task.save(update_fields=["status"])
        pending = add_pending_submission(self.task, reviewer=self.reviewer)
        grant(self.reviewer, "tasks.view_project", "submissions.review")
        self.assertEqual(self.get(self.reviewer).data["pending"], pending.pk)
        grant(self.manager, "tasks.view_all", "submissions.review", "submissions.view_all")
        self.assertIsNone(self.get(self.manager).data["pending"])


class TamperingTests(WorkspaceFixture):
    def setUp(self):
        grant(self.manager, "tasks.view_all", "comments.view", "activity.view", "submissions.view_all")
        self.login(self.manager)

    def test_unsupported_filters_and_bad_ranges(self):
        for path, params in (("comments/", {"page": 2}), ("submissions/", {"cursor": "x"}),
                             ("activity/", {"start": "2026-02-01", "end": "2026-01-01"}),
                             ("comments/", {"cursor": "forged"}), ("activity/", {"order": "pk"})):
            self.assertEqual(self.client.get(self.url(path), params).status_code, 400, (path, params))

    def test_cursor_is_bound_to_task(self):
        other = make_task(self.project, self.employee, title="Second")
        TaskComment.objects.bulk_create(
            TaskComment(task=task, author=self.employee, author_membership_id_snapshot=self.employee.pk, body=str(i))
            for task in (self.task, other) for i in range(30)
        )
        cursor = self.client.get(self.url("comments/")).data["next"]
        self.assertEqual(self.client.get(self.url("comments/", other), {"cursor": cursor}).status_code, 400)

    def test_unknown_event_source_and_foreign_event(self):
        self.assertEqual(self.client.get(self.url("activity/unknown/1/")).status_code, 404)
        other = make_task(self.project, self.employee, title="Second")
        comment = TaskComment.objects.create(task=other, author=self.employee,
                                             author_membership_id_snapshot=self.employee.pk, body="x")
        self.assertEqual(self.client.get(self.url(f"activity/comment/{comment.pk}/")).status_code, 404)

    def test_comment_file_filter_is_optional(self):
        plain = TaskComment.objects.create(task=self.task, author=self.employee,
                                           author_membership_id_snapshot=self.employee.pk, body="plain")
        filed = TaskComment.objects.create(task=self.task, author=self.employee,
                                           author_membership_id_snapshot=self.employee.pk, body="")
        TaskCommentAttachment.objects.create(comment=filed, evidence_type="document", file="c/x.txt",
                                             original_filename="x.txt", validated_content_type="text/plain", file_size=1)
        ids = lambda **params: [row["id"] for row in self.client.get(self.url("comments/"), params).data["results"]]
        self.assertEqual(sorted(ids()), sorted([plain.pk, filed.pk]))
        self.assertEqual(ids(files="true"), [filed.pk])
        self.assertEqual(ids(files="false"), [plain.pk])
        self.assertEqual(self.client.get(self.url("comments/")).data["count"], 2)
