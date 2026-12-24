from django.utils import timezone
from rest_framework.test import APITestCase

from ..models import Task, TaskComment, ProjectManagementAuditEvent
from .support import (
    API, add_member, add_pending_submission, add_review, enable_project_management, grant,
    make_company, make_membership, make_project, make_task, make_user,
)


class WorkspaceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = make_company("Workspace")
        enable_project_management(cls.company)
        cls.manager = make_membership(make_user("manager@workspace.test"), cls.company)
        cls.employee = make_membership(make_user("employee@workspace.test"), cls.company)
        cls.project = make_project(cls.company, cls.manager, code="WS")
        add_member(cls.project, cls.employee, cls.manager.user)
        cls.task = make_task(cls.project, cls.employee, title="Check workspace")
        cls.url = API + f"tasks/{cls.task.pk}/workspace/"
        grant(cls.manager, "tasks.view_all", "projects.manage_assigned", "projects.view_own",
              "members.view", "tasks.update", "tasks.reassign", "submissions.review")
        grant(cls.employee, "tasks.view_own")

    def setUp(self):
        self.client.force_authenticate(user=self.manager.user, token={"company_id": self.company.pk})

    def read(self, path="", **params):
        response = self.client.get(self.url + path, params)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_atomic_edit(self):
        rev = self.read()["revision"]
        data = {"revision": rev, "title": "New title", "assignee_membership_id": 999999}
        self.assertEqual(self.client.patch(self.url, data, format="json").status_code, 400)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Check workspace")
        data["assignee_membership_id"] = self.manager.pk
        response = self.client.patch(self.url, data, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["task"]["title"], "New title")
        self.assertEqual(self.task.assignment_history.count(), 1)
        self.assertEqual(self.client.patch(self.url, data, format="json").status_code, 409)
        self.assertEqual(self.read("people/", field="assignee")["results"][0]["id"], self.manager.pk)

    def test_review_only_and_pairing(self):
        self.task.status = Task.Status.IN_REVIEW
        self.task.save()
        row = add_pending_submission(self.task, reviewer=self.manager)
        self.assertEqual(self.read()["pending"], row.pk)
        self.assertNotIn("latest", self.read())
        self.assertEqual(self.client.get(self.url + "submissions/").status_code, 403)
        self.assertTrue(self.read(f"submissions/{row.pk}/")["can_decide"])
        other = make_task(self.project, self.employee, title="Other")
        wrong = add_pending_submission(other, reviewer=self.manager)
        self.assertEqual(self.client.get(self.url + f"submissions/{wrong.pk}/").status_code, 404)

    def test_bounded_versions(self):
        grant(self.manager, "submissions.view_all")
        for version in range(1, 28):
            add_review(self.task, "changes_requested", reviewer=self.manager, version=version)
        self.assertEqual(self.read()["latest"]["version"], 27)
        self.assertNotIn("files", self.read()["latest"])
        self.assertEqual(len(self.read("reviews/", decision="changes_requested")["results"]), 25)
        self.assertEqual(len(self.read("submissions/", page=2)["results"]), 2)
        self.assertEqual(self.read("reviews/", version=3)["count"], 1)

    def test_scoped_timeline_and_comments(self):
        grant(self.manager, "activity.view")
        TaskComment.objects.bulk_create([
            TaskComment(task=self.task, author=self.employee, author_membership_id_snapshot=self.employee.pk,
                        body=f"Comment {i}") for i in range(51)
        ])
        TaskComment.objects.update(created_at=timezone.now())
        event = ProjectManagementAuditEvent.objects.create(
            company=self.company, target_type="task", target_id=str(self.task.pk),
            event_type="policy.task_assigned", after_state={"snapshot": "hidden", "policy_id": 2},
        )
        self.assertEqual(len(self.read("activity/")["results"]), 1)
        self.assertNotIn("hidden", str(self.read(f"activity/audit/{event.pk}/")))
        grant(self.manager, "comments.view")
        self.assertEqual(len(self.read()["recent"]), 3)
        for path in ("comments/", "activity/"):
            first = self.read(path)
            second = self.read(path, cursor=first["next"])
            self.assertEqual(self.read(path, cursor=second["previous"])["results"], first["results"])
            self.assertEqual(len(second["results"]), 25)
            self.assertEqual(self.client.get(self.url + path, {"cursor": first["next"], "search": "x"}).status_code, 400)

    def test_no_derived_grants(self):
        grant(self.employee, "comments.create", "tasks.update")
        self.client.force_authenticate(user=self.employee.user, token={"company_id": self.company.pk})
        actions = self.read()["actions"]
        self.assertTrue(actions["comment"])
        self.assertFalse(actions["comments"])
        self.assertFalse(actions["edit"])
        for path in ("comments/", "activity/", "reviews/", "people/?field=assignee"):
            self.assertEqual(self.client.get(self.url + path).status_code, 403)
