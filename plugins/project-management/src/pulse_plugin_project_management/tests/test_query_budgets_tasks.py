"""Query budgets for task, review, activity and project list endpoints.

Each endpoint is measured on a small dataset and again after the dataset grows.
Equal counts mean query volume does not depend on how many projects, tasks,
submissions and reviews exist. These are development-size measurements only.
"""

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from pulse_plugin_project_management.dates import company_today
from pulse_plugin_project_management.models import Task

from .support import (
    API, add_member, add_review, days_from, enable_project_management, grant, make_company,
    make_membership, make_project, make_task, make_user,
)


class TaskEndpointBudgetTests(APITestCase):
    def setUp(self):
        self.company = make_company("Task Budget Co")
        enable_project_management(self.company)
        self.manager_user = make_user("task-budget-manager@budget.test")
        self.manager = make_membership(self.manager_user, self.company)
        grant(
            self.manager, "projects.view_all", "projects.manage_all", "tasks.view_all", "tasks.view_project",
            "submissions.view_all", "submissions.review", "reviews.view", "activity.view", "overview.view",
        )
        self.today = company_today(self.company)
        self.index = 0
        self.project = make_project(self.company, self.manager, code="BUDGET-P0")
        self.grow(2)
        self.client.force_authenticate(user=self.manager_user, token={"company_id": self.company.pk})

    def grow(self, count):
        for _ in range(count):
            self.index += 1
            user = make_user(f"task-budget-{self.index}@budget.test")
            membership = make_membership(user, self.company)
            add_member(self.project, membership, self.manager_user)
            task = make_task(self.project, membership, title=f"Budget task {self.index}", status=Task.Status.IN_REVIEW, due_date=days_from(self.today, 3))
            add_review(task, "changes_requested", reviewer=self.manager, feedback="Revise")
            make_task(self.project, membership, title=f"Second {self.index}", status=Task.Status.TODO, due_date=days_from(self.today, -1))

    def measure(self):
        first_task = Task.objects.filter(project=self.project).order_by("code").first()
        paths = {
            "project_list": ("projects/", {"page_size": 100}),
            "project_tasks": (f"projects/{self.project.pk}/tasks/", {"page_size": 100}),
            "task_detail": (f"tasks/{first_task.pk}/", {}),
            "task_submissions": (f"tasks/{first_task.pk}/submissions/", {}),
            "task_activity": (f"tasks/{first_task.pk}/activity/", {}),
            "review_queue": ("task-reviews/", {"page_size": 100}),
        }
        counts = {}
        for name, (path, params) in paths.items():
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(API + path, params)
            self.assertEqual(response.status_code, 200, (name, response.status_code))
            counts[name] = len(ctx.captured_queries)
        return counts

    def test_task_and_review_query_counts_do_not_grow_with_data(self):
        baseline = self.measure()
        self.grow(8)
        self.assertEqual(self.measure(), baseline)
