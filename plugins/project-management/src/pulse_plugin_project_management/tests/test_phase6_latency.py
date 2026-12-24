"""Small, repeatable local endpoint latency sample using disposable test data."""

from time import perf_counter
from datetime import timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext

from pulse_plugin_project_management.models import Task

from .support import API, add_review, grant, make_task
from .test_monitoring import MonitoringBase


class Phase6LatencySample(MonitoringBase):
    def test_representative_endpoint_latency(self):
        grant(self.manager, "activity.view")
        tasks = [
            make_task(self.project, self.employee, title=f"Latency task {index}", status=Task.Status.IN_REVIEW)
            for index in range(10)
        ]
        for task in tasks[:3]:
            add_review(task, "changes_requested", reviewer=self.manager)
        self.as_user(self.manager_user, self.acme)
        paths = {
            "project list": "projects/",
            "task list": "tasks/",
            "task details": f"tasks/{tasks[0].pk}/",
            "task reviews": "task-reviews/",
            "overview": "overview/",
            "calendar": "calendar/",
            "reports": "reports/project-progress/",
            "workload": "workload/",
            "submission history": f"tasks/{tasks[0].pk}/submissions/",
            "activity history": f"tasks/{tasks[0].pk}/activity/",
        }
        print("Phase 6 local sample: 2 companies, 2 projects, 11 tasks, 3 reviews; 3 warm requests per endpoint")
        for name, path in paths.items():
            params = {"start": self.today.isoformat(), "end": (self.today + timedelta(days=10)).isoformat()} if name == "calendar" else {}
            self.client.get(API + path, params)
            elapsed = []
            queries = []
            for _ in range(3):
                started = perf_counter()
                with CaptureQueriesContext(connection) as captured:
                    response = self.client.get(API + path, params)
                elapsed.append(round((perf_counter() - started) * 1000, 1))
                queries.append(len(captured.captured_queries))
                self.assertEqual(response.status_code, 200, (name, response.status_code))
            print(f"{name}: ms={elapsed}; queries={queries}")
