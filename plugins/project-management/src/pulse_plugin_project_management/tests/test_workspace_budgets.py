"""Workspace query budgets (P1, P2) and an opt-in volume measurement.

The budget tests always run: query counts must not grow with history size and
every page stays bounded. ``WorkspaceVolumeMeasurement`` builds the approved
target fixture (1,000 submissions, 1,000 decisions, 10,000 comments, 50,000
activity records) in the disposable test database and prints timings, query
counts, payload sizes and EXPLAIN ANALYZE results. Enable it with
``PULSE_PM_WORKSPACE_VOLUME=1``.
"""
import json
import os
import statistics
import unittest
from datetime import timedelta
from time import perf_counter

from django.core import signing
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from ..models import (
    ProjectManagementAuditEvent, Task, TaskAssignmentHistory, TaskComment, TaskCommentAttachment,
    TaskSubmission, TaskSubmissionAttachment, TaskSubmissionLink, TaskSubmissionReview,
)
from .support import grant, make_task
from .test_workspace_access import WorkspaceFixture

READ_ALL = ("tasks.view_all", "submissions.view_all", "submissions.review", "comments.view", "activity.view",
            "attachments.view", "projects.manage_assigned", "projects.view_own", "members.view", "tasks.update",
            "tasks.reassign", "policies.view", "policies.assign")
PATHS = ("", "submissions/", "reviews/", "comments/", "activity/")


def build_history(task, *, author, reviewer, versions, comments, audits, files=0):
    now = timezone.now()
    rows = TaskSubmission.objects.bulk_create(
        TaskSubmission(task=task, version=v, submitter=author, submitter_membership_id_snapshot=author.pk,
                       subject=author, subject_membership_id_snapshot=author.pk, reviewer=reviewer,
                       reviewer_membership_id_snapshot=reviewer.pk, description=f"Work {v}",
                       status="submitted", submitted_at=now - timedelta(minutes=versions - v))
        for v in range(1, versions + 1)
    )
    TaskSubmissionReview.objects.bulk_create(
        TaskSubmissionReview(submission=row, decision="changes_requested", feedback=f"Feedback {row.version}",
                             reviewer=reviewer, reviewer_membership_id_snapshot=reviewer.pk)
        for row in rows
    )
    for row in rows[-files:] if files else []:
        TaskSubmissionLink.objects.create(submission=row, url="https://example.com/a", created_by_membership_id_snapshot=author.pk)
        TaskSubmissionAttachment.objects.create(
            submission=row, evidence_type="document", file="e/a.txt", original_filename="a.txt",
            validated_content_type="text/plain", file_size=1, uploading_membership_id_snapshot=author.pk)
    made = TaskComment.objects.bulk_create(
        TaskComment(task=task, author=author, author_membership_id_snapshot=author.pk, body=f"Comment {i}")
        for i in range(comments)
    )
    for comment in made[-files:] if files else []:
        TaskCommentAttachment.objects.create(comment=comment, evidence_type="document", file="c/a.txt",
                                             original_filename="a.txt", validated_content_type="text/plain", file_size=1)
    TaskAssignmentHistory.objects.bulk_create(
        TaskAssignmentHistory(task=task, to_membership=author, to_membership_id_snapshot=author.pk,
                              from_membership=reviewer, from_membership_id_snapshot=reviewer.pk, actor=reviewer)
        for _ in range(min(audits, 10))
    )
    targets = [("task", str(task.pk))] + [("task_submission", str(row.pk)) for row in rows]
    events = ("submission.submitted", "submission.changes_requested", "submission.link_added", "reviewer.reassigned")
    ProjectManagementAuditEvent.objects.bulk_create(
        (ProjectManagementAuditEvent(
            company_id=task.project.company_id, actor=reviewer, actor_membership_id_snapshot=reviewer.pk,
            event_type=events[i % len(events)], target_type=targets[i % len(targets)][0],
            target_id=targets[i % len(targets)][1], before_state={"task_status": "in_review"},
            after_state={"task_status": "in_progress", "decision": "changes_requested"})
         for i in range(audits)),
        batch_size=5000,
    )
    return rows


class WorkspaceQueryBudgets(WorkspaceFixture):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        grant(cls.manager, *READ_ALL)
        cls.small = make_task(cls.project, cls.employee, title="Small", status=Task.Status.IN_REVIEW)
        cls.large = make_task(cls.project, cls.employee, title="Large", status=Task.Status.IN_REVIEW)
        build_history(cls.small, author=cls.employee, reviewer=cls.manager, versions=2, comments=2, audits=2, files=1)
        build_history(cls.large, author=cls.employee, reviewer=cls.manager, versions=60, comments=60, audits=120, files=30)

    def measure(self, task, path="", **params):
        self.login(self.manager)
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(self.url(path, task), params)
        self.assertEqual(response.status_code, 200, (path, response.data))
        return len(captured.captured_queries), response.data

    def test_query_count_does_not_grow_with_history(self):
        for path in PATHS:
            small, _ = self.measure(self.small, path)
            large, data = self.measure(self.large, path)
            self.assertEqual(small, large, path)
            self.assertLessEqual(large, 30, path)
            if path:
                self.assertLessEqual(len(data["results"]), 25, path)

    def test_overview_is_bounded(self):
        _, data = self.measure(self.large)
        self.assertLessEqual(len(data["recent"]), 3)
        self.assertLessEqual(len(json.dumps(data, default=str)), 12000)
        for key in ("results", "submissions", "comments", "activity"):
            self.assertNotIn(key, data)

    def test_detail_and_people_queries_are_constant(self):
        row = self.large.submissions.order_by("-version").first()
        detail, _ = self.measure(self.large, f"submissions/{row.pk}/")
        small = self.small.submissions.order_by("-version").first()
        self.assertEqual(detail, self.measure(self.small, f"submissions/{small.pk}/")[0])
        people, data = self.measure(self.large, "people/", field="reviewer")
        self.assertLessEqual(people, 20)
        self.assertLessEqual(len(data["results"]), 20)


@unittest.skipUnless(os.environ.get("PULSE_PM_WORKSPACE_VOLUME") == "1", "set PULSE_PM_WORKSPACE_VOLUME=1")
class WorkspaceVolumeMeasurement(WorkspaceFixture):
    RUNS = 20

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        grant(cls.manager, *READ_ALL)
        cls.target = make_task(cls.project, cls.employee, title="Volume", status=Task.Status.IN_REVIEW)
        started = perf_counter()
        # 10,000 comments + 40,000 audit + 10 assignments = 50,010 activity records.
        build_history(cls.target, author=cls.employee, reviewer=cls.manager, versions=1000, comments=10000,
                      audits=40000, files=25)
        cls.fixture_seconds = round(perf_counter() - started, 1)
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE")

    def cursor_at(self, kind, source, row, stamp):
        binding = [str(self.target.pk), self.manager.pk, kind, []]
        return signing.dumps([binding, False, stamp.isoformat(), source, row.pk], salt="pm.history", compress=True)

    def sample(self, name, path, **params):
        self.login(self.manager)
        url = self.url(path, self.target)
        started = perf_counter()
        cold = self.client.get(url, params)
        cold_ms = (perf_counter() - started) * 1000
        self.assertEqual(cold.status_code, 200, (name, cold.data))
        timings = []
        for _ in range(self.RUNS):
            with CaptureQueriesContext(connection) as captured:
                started = perf_counter()
                response = self.client.get(url, params)
                timings.append((perf_counter() - started) * 1000)
        slowest = max(captured.captured_queries, key=lambda q: float(q["time"]))
        with connection.cursor() as cursor:
            cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + slowest["sql"])
            plan = [line[0] for line in cursor.fetchall()]
        rows = len(response.data.get("results", [])) if isinstance(response.data, dict) else 1
        timings.sort()
        p95 = timings[int(len(timings) * 0.95) - 1]
        print(f"{name}: cold={cold_ms:.1f}ms p50={statistics.median(timings):.1f}ms p95={p95:.1f}ms "
              f"queries={len(captured.captured_queries)} rows={rows} bytes={len(response.content)} "
              f"slowest_sql={float(slowest['time']) * 1000:.1f}ms | {plan[-1].strip()} | {plan[0].strip()[:110]}")
        return response.data

    def test_target_volume(self):
        print(f"\nWorkspace volume fixture built in {self.fixture_seconds}s: "
              f"{TaskSubmission.objects.filter(task=self.target).count()} submissions, "
              f"{TaskSubmissionReview.objects.filter(submission__task=self.target).count()} decisions, "
              f"{TaskComment.objects.filter(task=self.target).count()} comments, "
              f"{ProjectManagementAuditEvent.objects.count()} audit events")
        self.sample("overview", "")
        self.sample("submissions first", "submissions/")
        self.sample("submissions deep (page 40)", "submissions/", page=40)
        self.sample("submissions filtered", "submissions/", search="Work 99", person="Employee")
        self.sample("reviews first", "reviews/")
        self.sample("reviews deep (page 40)", "reviews/", page=40)
        self.sample("reviews filtered", "reviews/", decision="changes_requested", version=500)
        middle = TaskComment.objects.filter(task=self.target).order_by("created_at", "pk")[5000]
        self.sample("comments first", "comments/")
        self.sample("comments deep (cursor at 5,000)", "comments/", cursor=self.cursor_at("comments", "comment", middle, middle.created_at))
        self.sample("comments filtered", "comments/", search="Comment 99", files="true")
        self.sample("activity first", "activity/")
        event = ProjectManagementAuditEvent.objects.order_by("created_at", "pk")[20000]
        self.sample("activity deep (cursor at 20,000)", "activity/", cursor=self.cursor_at("activity", "audit", event, event.created_at))
        self.sample("activity filtered", "activity/", event="submission.submitted", person="Manager")
        self.sample("activity by version", "activity/", version=500)
        row = TaskSubmission.objects.get(task=self.target, version=1000)
        self.sample("submission detail", f"submissions/{row.pk}/")
