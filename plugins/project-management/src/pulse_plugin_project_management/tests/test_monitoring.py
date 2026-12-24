from datetime import datetime, time, timedelta, timezone as dt_timezone
from unittest import mock

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.memberships.models import CompanyMembership
from pulse_plugin_project_management.dates import company_today
from pulse_plugin_project_management.models import Project, Task, TaskSubmission, TaskSubmissionReview

from .support import (
    API, add_member, add_pending_submission, add_review, days_from, disable_project_management,
    enable_project_management, grant, make_company, make_membership, make_project, make_task, make_user,
)


class MonitoringBase(APITestCase):
    """Two companies. Manager sees everything in Acme; employee sees only own work."""

    def setUp(self):
        self.acme = make_company("Acme Monitor")
        self.other = make_company("Other Monitor")
        enable_project_management(self.acme)
        enable_project_management(self.other)

        self.manager_user = make_user("manager@acme.test")
        self.employee_user = make_user("employee@acme.test")
        self.second_user = make_user("second@acme.test")
        self.manager = make_membership(self.manager_user, self.acme)
        self.employee = make_membership(self.employee_user, self.acme)
        self.second = make_membership(self.second_user, self.acme)
        self.foreign_user = make_user("foreign@other.test")
        self.foreign = make_membership(self.foreign_user, self.other)

        grant(
            self.manager, "overview.view", "calendar.view", "reports.view", "workload.view",
            "projects.view_all", "projects.manage_all", "tasks.view_all", "tasks.view_project",
            "submissions.view_all", "submissions.review",
        )
        grant(self.employee, "overview.view", "calendar.view", "reports.view", "projects.view_own", "tasks.view_own", "submissions.view_own")
        grant(self.second, "tasks.view_own", "tasks.view_project")
        grant(self.foreign, "overview.view", "calendar.view", "reports.view", "workload.view", "projects.view_all", "tasks.view_all", "submissions.view_all")

        self.today = company_today(self.acme)
        self.project = make_project(self.acme, self.manager, code="PRJ-A", due_date=days_from(self.today, 30))
        add_member(self.project, self.employee, self.manager_user)
        add_member(self.project, self.second, self.manager_user)

        self.foreign_project = make_project(self.other, self.foreign, code="PRJ-O")
        make_task(self.foreign_project, self.foreign, title="Foreign work", status=Task.Status.TODO, due_date=days_from(self.today, -1))

    def as_user(self, user, company):
        self.client.force_authenticate(user=user, token={"company_id": company.pk})

    def get(self, path, params=None):
        return self.client.get(API + path, params or {})


class OverviewMetricTests(MonitoringBase):
    def make_mixed_tasks(self):
        today = self.today
        make_task(self.project, self.employee, title="Todo overdue", status=Task.Status.TODO, due_date=days_from(today, -1))
        make_task(self.project, self.employee, title="In progress", status=Task.Status.IN_PROGRESS, due_date=days_from(today, 3))
        changed = make_task(self.project, self.employee, title="Changes asked", status=Task.Status.IN_PROGRESS)
        add_review(changed, TaskSubmissionReview.Decision.CHANGES_REQUESTED, reviewer=self.manager)
        make_task(self.project, self.employee, title="Awaiting review", status=Task.Status.IN_REVIEW, due_date=days_from(today, 2))
        make_task(self.project, self.second, title="Done", status=Task.Status.COMPLETED, due_date=days_from(today, -5))
        make_task(self.project, self.second, title="Dropped", status=Task.Status.CANCELLED, due_date=days_from(today, -5))

    def test_each_metric_maps_to_one_status_without_overlap(self):
        self.make_mixed_tasks()
        self.as_user(self.manager_user, self.acme)

        tasks = self.get("overview/").data["tasks"]

        self.assertEqual(tasks["total"], 5)
        self.assertEqual(tasks["pending"], 1)
        self.assertEqual(tasks["in_progress"], 1)
        self.assertEqual(tasks["requiring_changes"], 1)
        self.assertEqual(tasks["awaiting_review"], 1)
        self.assertEqual(tasks["completed"], 1)
        self.assertEqual(tasks["cancelled"], 1)
        self.assertEqual(tasks["overdue"], 1)
        self.assertEqual(tasks["upcoming"], 2)
        self.assertEqual(tasks["progress_percent"], 20)
        self.assertEqual(
            tasks["pending"] + tasks["in_progress"] + tasks["requiring_changes"]
            + tasks["awaiting_review"] + tasks["completed"],
            tasks["total"],
        )

    def test_employee_sees_only_own_tasks(self):
        self.make_mixed_tasks()
        self.as_user(self.employee_user, self.acme)

        tasks = self.get("overview/").data["tasks"]

        self.assertEqual(tasks["total"], 4)
        self.assertEqual(tasks["completed"], 0)

    def test_other_company_tasks_are_not_counted(self):
        self.as_user(self.manager_user, self.acme)
        tasks = self.get("overview/").data["tasks"]
        self.assertEqual(tasks["total"], 0)
        self.assertEqual(tasks["overdue"], 0)

    def test_task_metrics_need_overview_permission(self):
        self.make_mixed_tasks()
        grant(self.second, "projects.view_own")
        self.as_user(self.second_user, self.acme)

        body = self.get("overview/").data

        self.assertIn("by_status", body)
        self.assertNotIn("tasks", body)

    def test_company_timezone_defines_today(self):
        # 20:00 UTC on 20 Dec is already 21 Dec in Kiritimati and still 20 Dec in Los Angeles.
        instant = datetime(2026, 12, 20, 20, 0, tzinfo=dt_timezone.utc)
        kiritimati = make_company("Kiritimati Co", "Pacific/Kiritimati")
        los_angeles = make_company("Los Angeles Co", "America/Los_Angeles")
        self.assertEqual(company_today(kiritimati, instant), datetime(2026, 12, 21).date())
        self.assertEqual(company_today(los_angeles, instant), datetime(2026, 12, 20).date())

        with mock.patch("django.utils.timezone.now", return_value=instant):
            for company, expected_overdue in ((kiritimati, 1), (los_angeles, 0)):
                enable_project_management(company)
                user = make_user(f"owner@{company.pk}.test")
                owner = make_membership(user, company)
                grant(owner, "overview.view", "projects.view_all", "tasks.view_all")
                project = make_project(company, owner, code=f"PRJ-TZ{company.pk}")
                make_task(project, owner, title="Due at local midnight", due_date=datetime(2026, 12, 20).date())
                self.as_user(user, company)
                self.assertEqual(self.get("overview/").data["tasks"]["overdue"], expected_overdue)


class ProjectProgressTests(MonitoringBase):
    def test_empty_project_reports_zero_progress(self):
        empty = make_project(self.acme, self.manager, code="PRJ-EMPTY")
        self.as_user(self.manager_user, self.acme)

        body = self.get(f"projects/{empty.pk}/progress/").data

        self.assertEqual(body["tasks"]["total"], 0)
        self.assertEqual(body["tasks"]["progress_percent"], 0)

    def test_cancelled_tasks_leave_the_denominator_and_review_is_not_completion(self):
        make_task(self.project, self.employee, title="Done", status=Task.Status.COMPLETED)
        make_task(self.project, self.employee, title="In review", status=Task.Status.IN_REVIEW)
        make_task(self.project, self.second, title="Todo", status=Task.Status.TODO)
        make_task(self.project, self.second, title="Cancelled", status=Task.Status.CANCELLED)
        self.as_user(self.manager_user, self.acme)

        progress = self.get(f"projects/{self.project.pk}/progress/").data

        self.assertEqual(progress["tasks"]["total"], 3)
        self.assertEqual(progress["tasks"]["completed"], 1)
        self.assertEqual(progress["tasks"]["progress_percent"], 33)
        self.assertEqual(progress["tasks"]["awaiting_review"], 1)

    def test_member_workload_is_hidden_from_members_without_workload_permission(self):
        make_task(self.project, self.employee, title="Mine")
        self.as_user(self.employee_user, self.acme)

        progress = self.get(f"projects/{self.project.pk}/progress/").data

        self.assertFalse(progress["member_workload_visible"])
        self.assertIsNone(progress["member_workload"])

    def test_project_manager_sees_member_workload(self):
        make_task(self.project, self.employee, title="Mine")
        self.as_user(self.manager_user, self.acme)

        progress = self.get(f"projects/{self.project.pk}/progress/").data

        self.assertTrue(progress["member_workload_visible"])
        names = {row["email"]: row["active_tasks"] for row in progress["member_workload"]}
        self.assertEqual(names["employee@acme.test"], 1)


class MyTasksTests(MonitoringBase):
    def setUp(self):
        super().setUp()
        today = self.today
        self.todo = make_task(self.project, self.employee, title="Todo", status=Task.Status.TODO, due_date=days_from(today, -2), priority="low")
        self.progress = make_task(self.project, self.employee, title="Progress", status=Task.Status.IN_PROGRESS, due_date=days_from(today, 4), priority="urgent")
        self.changes = make_task(self.project, self.employee, title="Changes", status=Task.Status.IN_PROGRESS, due_date=None)
        add_review(self.changes, TaskSubmissionReview.Decision.CHANGES_REQUESTED, reviewer=self.manager)
        self.review = make_task(self.project, self.employee, title="Review", status=Task.Status.IN_REVIEW, due_date=days_from(today, 1))
        self.done = make_task(self.project, self.employee, title="Done", status=Task.Status.COMPLETED, due_date=days_from(today, -9))
        make_task(self.project, self.second, title="Not mine", status=Task.Status.TODO, due_date=days_from(today, -1))
        self.as_user(self.employee_user, self.acme)

    def titles(self, response):
        return [row["title"] for row in response.data["results"]]

    def test_buckets_partition_the_employee_work(self):
        expected = {
            "todo": ["Todo"],
            "in_progress": ["Progress"],
            "in_review": ["Review"],
            "changes_requested": ["Changes"],
            "completed": ["Done"],
            "overdue": ["Todo"],
            "upcoming": ["Review", "Progress"],
        }
        for bucket, titles in expected.items():
            with self.subTest(bucket=bucket):
                response = self.get("tasks/", {"mine": "true", "bucket": bucket, "ordering": "due_date"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(sorted(self.titles(response)), sorted(titles))

    def test_summary_counts_ignore_the_active_bucket(self):
        response = self.get("tasks/", {"mine": "true", "bucket": "completed"})

        self.assertEqual(response.data["summary"]["total"], 5)
        self.assertEqual(response.data["summary"]["overdue"], 1)
        self.assertEqual(response.data["summary"]["completed"], 1)

    def test_date_order_puts_undated_tasks_last(self):
        response = self.get("tasks/", {"mine": "true", "bucket": "open", "ordering": "due_date"})
        self.assertEqual(self.titles(response)[-1], "Changes")

    def test_priority_order_uses_urgency_not_alphabet(self):
        response = self.get("tasks/", {"mine": "true", "bucket": "open", "ordering": "priority"})
        self.assertEqual(self.titles(response)[0], "Progress")

    def test_invalid_bucket_and_ordering_are_rejected(self):
        self.assertEqual(self.get("tasks/", {"mine": "true", "bucket": "everything"}).status_code, 400)
        self.assertEqual(self.get("tasks/", {"mine": "true", "ordering": "owner; drop table"}).status_code, 400)

    def test_pagination_keeps_the_total(self):
        response = self.client.get(API + "tasks/", {"mine": "true", "bucket": "open", "page_size": 2})
        self.assertEqual(response.data["count"], 4)
        self.assertEqual(len(response.data["results"]), 2)


class CalendarTests(MonitoringBase):
    def setUp(self):
        super().setUp()
        self.inside = make_task(self.project, self.employee, title="Inside", due_date=days_from(self.today, 5))
        make_task(self.project, self.second, title="Other person", due_date=days_from(self.today, 6))
        make_task(self.project, self.employee, title="Outside", due_date=days_from(self.today, 90))
        self.overdue = make_task(self.project, self.employee, title="Late", due_date=days_from(self.today, -3))
        self.range = {"start": days_from(self.today, 0).isoformat(), "end": days_from(self.today, 10).isoformat()}

    def test_requires_calendar_permission(self):
        grant(self.second, "projects.view_own")
        self.as_user(self.second_user, self.acme)
        self.assertEqual(self.get("calendar/", self.range).status_code, 403)

    def test_requires_both_dates_and_a_sane_range(self):
        self.as_user(self.manager_user, self.acme)
        self.assertEqual(self.get("calendar/", {"start": self.range["start"]}).status_code, 400)
        wide = {"start": self.range["start"], "end": days_from(self.today, 200).isoformat()}
        self.assertEqual(self.get("calendar/", wide).status_code, 400)
        backwards = {"start": self.range["end"], "end": self.range["start"]}
        self.assertEqual(self.get("calendar/", backwards).status_code, 400)

    def test_items_are_limited_to_the_range_and_visible_records(self):
        self.as_user(self.manager_user, self.acme)
        items = {item["title"]: item for item in self.get("calendar/", self.range).data["items"]}

        self.assertIn("Inside", items)
        self.assertIn("Other person", items)
        self.assertNotIn("Outside", items)
        self.assertNotIn("Late", items)
        self.assertEqual(items["Inside"]["kind"], "task")

    def test_project_deadlines_appear_inside_their_range(self):
        self.as_user(self.manager_user, self.acme)
        window = {"start": days_from(self.today, 25).isoformat(), "end": days_from(self.today, 35).isoformat()}
        items = self.get("calendar/", window).data["items"]
        self.assertEqual([(item["kind"], item["title"]) for item in items], [("project", "Project PRJ-A")])

    def test_employee_only_sees_own_tasks(self):
        self.as_user(self.employee_user, self.acme)
        titles = {item["title"] for item in self.get("calendar/", self.range).data["items"]}
        self.assertIn("Inside", titles)
        self.assertNotIn("Other person", titles)

    def test_project_filter_and_upcoming_and_overdue_lists(self):
        self.as_user(self.manager_user, self.acme)
        body = self.get("calendar/", {**self.range, "project_id": str(self.project.pk), "status": "todo"}).data

        self.assertEqual({item["title"] for item in body["overdue"]}, {"Late"})
        self.assertIn("Inside", {item["title"] for item in body["upcoming"]})
        self.assertTrue(all(item["status"] == "todo" for item in body["items"] if item["kind"] == "task"))

    def test_module_disabled_blocks_calendar(self):
        disable_project_management(self.acme)
        self.as_user(self.manager_user, self.acme)
        self.assertEqual(self.get("calendar/", self.range).status_code, 403)


class WorkloadTests(MonitoringBase):
    def setUp(self):
        super().setUp()
        today = self.today
        make_task(self.project, self.employee, title="A", status=Task.Status.TODO, due_date=days_from(today, -1))
        make_task(self.project, self.employee, title="B", status=Task.Status.IN_REVIEW, due_date=days_from(today, 2))
        make_task(self.project, self.employee, title="C", status=Task.Status.COMPLETED, due_date=days_from(today, -4))
        make_task(self.project, self.employee, title="D", status=Task.Status.CANCELLED, due_date=days_from(today, -4))

    def row_for(self, body, membership):
        return next(row for row in body["results"] if row["membership_id"] == membership.pk)

    def test_counts_per_employee(self):
        self.as_user(self.manager_user, self.acme)
        row = self.row_for(self.get("workload/").data, self.employee)

        self.assertEqual(row["active_tasks"], 2)
        self.assertEqual(row["awaiting_review"], 1)
        self.assertEqual(row["completed"], 1)
        self.assertEqual(row["overdue"], 1)
        self.assertEqual(row["upcoming"], 1)
        self.assertEqual(row["assigned_projects"], 1)

    def test_requires_workload_permission(self):
        self.as_user(self.employee_user, self.acme)
        self.assertEqual(self.get("workload/").status_code, 403)

    def test_visibility_follows_task_scope(self):
        # The second member is on the project but their task is outside the
        # employee's scope, so the row appears with no task counts.
        make_task(self.project, self.second, title="Second's task", status=Task.Status.TODO, due_date=days_from(self.today, -1))
        grant(self.employee, "workload.view")
        self.as_user(self.employee_user, self.acme)
        body = self.get("workload/").data

        second_row = self.row_for(body, self.second)
        self.assertEqual(second_row["active_tasks"], 0)
        self.assertEqual(second_row["overdue"], 0)
        self.assertEqual(self.row_for(body, self.employee)["active_tasks"], 2)

    def test_module_disabled_blocks_workload(self):
        disable_project_management(self.acme)
        self.as_user(self.manager_user, self.acme)
        self.assertEqual(self.get("workload/").status_code, 403)


class ReportTests(MonitoringBase):
    def setUp(self):
        super().setUp()
        today = self.today
        self.task_a = make_task(self.project, self.employee, title="Report A", status=Task.Status.TODO, due_date=days_from(today, -2))
        make_task(self.project, self.second, title="Report B", status=Task.Status.COMPLETED, due_date=days_from(today, 2))
        make_task(self.project, self.second, title="Report C", status=Task.Status.IN_REVIEW, due_date=None)
        self.as_user(self.manager_user, self.acme)

    def test_project_progress_report_counts_and_filters(self):
        body = self.get("reports/project-progress/").data

        self.assertEqual(body["count"], 1)
        row = body["results"][0]
        self.assertEqual(row["total_tasks"], 3)
        self.assertEqual(row["completed_tasks"], 1)
        self.assertEqual(row["progress_percent"], 33)
        self.assertEqual(self.get("reports/project-progress/", {"status": "completed"}).data["count"], 0)

    def test_task_status_report_filters_by_due_date_and_reports_summary(self):
        window = {"due_after": days_from(self.today, -3).isoformat(), "due_before": days_from(self.today, 3).isoformat()}
        body = self.get("reports/task-status/", window).data

        self.assertEqual(body["count"], 2)
        self.assertEqual(body["summary"]["total"], 2)
        self.assertTrue(all(row["due_date"] is not None for row in body["results"]))

    def test_inverted_or_malformed_date_ranges_are_rejected(self):
        self.assertEqual(self.get("reports/task-status/", {"due_after": "2026-13-01"}).status_code, 400)
        self.assertEqual(self.get("reports/task-status/", {"due_after": "2026-12-10", "due_before": "2026-12-01"}).status_code, 400)

    def test_overdue_report_lists_only_overdue_open_tasks(self):
        body = self.get("reports/overdue-tasks/").data
        self.assertEqual([row["title"] for row in body["results"]], ["Report A"])
        self.assertEqual(body["summary"]["count"], 1)

    def test_overdue_report_is_paginated(self):
        body = self.client.get(API + "reports/task-status/", {"page_size": 1}).data
        self.assertEqual(body["count"], 3)
        self.assertEqual(len(body["results"]), 1)

    def test_employee_workload_report_needs_workload_permission(self):
        grant(self.employee, "reports.view")
        self.as_user(self.employee_user, self.acme)
        self.assertEqual(self.get("reports/employee-workload/").status_code, 403)

    def test_report_pages_need_reports_permission(self):
        self.as_user(self.second_user, self.acme)
        self.assertEqual(self.get("reports/project-progress/").status_code, 403)
        self.assertEqual(self.get("reports/overdue-tasks/").status_code, 403)

    def test_report_queries_do_not_grow_with_rows(self):
        def count_queries():
            with CaptureQueriesContext(connection) as ctx:
                response = self.get("reports/task-status/", {"page_size": 50})
                self.assertEqual(response.status_code, 200)
            return len(ctx.captured_queries)

        baseline = count_queries()
        for index in range(6):
            project = make_project(self.acme, self.manager, code=f"PRJ-GROW{index}")
            make_task(project, self.employee, title=f"Grow {index}", status=Task.Status.TODO, due_date=days_from(self.today, index))
        self.assertEqual(count_queries(), baseline)

    def test_submission_report_uses_company_local_day_bounds(self):
        # 23:30 on 20 Dec in Kolkata is 18:00 UTC; it belongs to the 20 Dec report.
        task = make_task(self.project, self.employee, title="Submitted late", status=Task.Status.IN_REVIEW)
        submission = add_pending_submission(task, reviewer=self.manager)
        local_late = timezone.make_aware(datetime(2026, 12, 20, 23, 30), timezone=self.acme_zone())
        TaskSubmission.objects.filter(pk=submission.pk).update(submitted_at=local_late)

        on_day = self.get("reports/submissions/", {"submitted_after": "2026-12-20", "submitted_before": "2026-12-20"}).data
        next_day = self.get("reports/submissions/", {"submitted_after": "2026-12-21"}).data

        self.assertEqual([row["id"] for row in on_day["results"]], [submission.pk])
        self.assertNotIn(submission.pk, [row["id"] for row in next_day["results"]])

    def test_submission_summary_counts_review_states(self):
        task = make_task(self.project, self.employee, title="Reviewed", status=Task.Status.COMPLETED)
        add_review(task, TaskSubmissionReview.Decision.APPROVED, reviewer=self.manager)
        body = self.get("reports/submissions/").data
        self.assertEqual(body["summary"]["approved"], 1)

    def acme_zone(self):
        from zoneinfo import ZoneInfo
        return ZoneInfo(self.acme.timezone)


class ModuleAndScopeTests(MonitoringBase):
    def test_module_disabled_blocks_every_monitoring_page(self):
        disable_project_management(self.acme)
        self.as_user(self.manager_user, self.acme)
        for path in ("overview/", "workload/", "calendar/", "reports/project-progress/", "reports/overdue-tasks/"):
            with self.subTest(path=path):
                self.assertEqual(self.get(path, {"start": "2026-12-01", "end": "2026-12-02"}).status_code, 403)

    def test_inactive_membership_loses_monitoring(self):
        self.employee.status = CompanyMembership.Status.SUSPENDED
        self.employee.save(update_fields=["status"])
        self.as_user(self.employee_user, self.acme)
        self.assertEqual(self.get("overview/").status_code, 403)
