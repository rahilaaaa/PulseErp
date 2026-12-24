"""Permission registration, workload access, tenant isolation and query budgets.

Query budgets compare a small dataset with a larger one on the same endpoint.
Equal counts mean the number of queries does not grow with projects, tasks or
employees. They are measured, not assumed.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from apps.authorization.management.commands.sync_system_role_permissions import ROLE_PERMISSION_MAP
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.permission_registration import register_plugin_permissions
from apps.memberships.models import CompanyMembership
from pulse_plugin_project_management.dates import company_today
from pulse_plugin_project_management.models import Project
from pulse_plugin_project_management.plugin import plugin

from .support import (
    API, add_member, days_from, disable_project_management, enable_project_management, grant,
    make_company, make_membership, make_project, make_task, make_user,
)

MODULE = "project_management"


class PermissionRegistrationTests(TestCase):
    def test_manifest_declares_workload_view_in_its_namespace(self):
        codenames = [definition.codename for definition in plugin.manifest.permissions]
        self.assertIn("project_management.workload.view", codenames)
        self.assertEqual(len(codenames), len(set(codenames)))
        self.assertTrue(all(codename.startswith("project_management.") for codename in codenames))

    def test_registration_is_idempotent(self):
        register_plugin_permissions(plugin.manifest)
        first = Permission.objects.filter(module_key=MODULE).count()
        register_plugin_permissions(plugin.manifest)
        self.assertEqual(Permission.objects.filter(module_key=MODULE).count(), first)
        self.assertEqual(first, len(plugin.manifest.permissions))

    def test_system_roles_are_not_granted_project_management_permissions(self):
        granted = set().union(*ROLE_PERMISSION_MAP.values())
        self.assertFalse({codename for codename in granted if codename.startswith("project_management.")})

    def test_existing_custom_role_does_not_gain_workload_view_on_sync(self):
        register_plugin_permissions(plugin.manifest)
        company = make_company("Role Sync Co")
        role = CompanyRole.objects.create(company=company, name="Reports only", slug="reports-only")
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename="project_management.reports.view"))

        register_plugin_permissions(plugin.manifest)

        granted = set(RolePermission.objects.filter(role=role).values_list("permission__codename", flat=True))
        self.assertEqual(granted, {"project_management.reports.view"})


class WorkloadAccessTests(APITestCase):
    def setUp(self):
        self.acme = make_company("Acme Access")
        self.other = make_company("Other Access")
        enable_project_management(self.acme)
        enable_project_management(self.other)

        self.manager_user = make_user("access-manager@acme.test")
        self.employee_user = make_user("access-employee@acme.test")
        self.manager = make_membership(self.manager_user, self.acme)
        self.employee = make_membership(self.employee_user, self.acme)
        grant(self.manager, "workload.view", "reports.view", "projects.view_all", "tasks.view_all")
        grant(self.employee, "reports.view", "calendar.view", "projects.view_own", "tasks.view_own")

        self.foreign_user = make_user("access-foreign@other.test")
        self.foreign = make_membership(self.foreign_user, self.other)
        grant(self.foreign, "workload.view", "reports.view", "projects.view_all", "tasks.view_all")

        self.today = company_today(self.acme)
        self.project = make_project(self.acme, self.manager, code="PRJ-ACC")
        add_member(self.project, self.employee, self.manager_user)
        make_task(self.project, self.employee, title="Acme task", due_date=days_from(self.today, 2))

        self.other_project = make_project(self.other, self.foreign, code="PRJ-OTH")
        make_task(self.other_project, self.foreign, title="Other task", due_date=days_from(self.today, 2))

    def as_user(self, user, company):
        self.client.force_authenticate(user=user, token={"company_id": company.pk})

    def test_authorized_user_reads_workload(self):
        self.as_user(self.manager_user, self.acme)
        response = self.client.get(API + "workload/")
        self.assertEqual(response.status_code, 200)
        emails = {row["email"] for row in response.data["results"]}
        self.assertIn(self.employee_user.email, emails)

    def test_user_without_workload_permission_is_refused_on_every_workload_path(self):
        self.as_user(self.employee_user, self.acme)
        self.assertEqual(self.client.get(API + "workload/").status_code, 403)
        self.assertEqual(self.client.get(API + "reports/employee-workload/").status_code, 403)

    def test_workload_is_absent_from_project_progress_without_permission(self):
        self.as_user(self.employee_user, self.acme)
        response = self.client.get(API + f"projects/{self.project.pk}/progress/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["member_workload_visible"])
        self.assertIsNone(response.data["member_workload"])

    def test_company_token_cannot_read_another_company_workload(self):
        self.as_user(self.manager_user, self.other)
        self.assertEqual(self.client.get(API + "workload/").status_code, 403)

    def test_workload_rows_never_include_another_company(self):
        self.as_user(self.foreign_user, self.other)
        response = self.client.get(API + "workload/")
        self.assertEqual(response.status_code, 200)
        emails = {row["email"] for row in response.data["results"]}
        self.assertNotIn(self.employee_user.email, emails)
        self.assertNotIn(self.manager_user.email, emails)

    def test_module_disabled_refuses_workload_without_touching_other_company(self):
        disable_project_management(self.acme)
        self.as_user(self.manager_user, self.acme)
        self.assertEqual(self.client.get(API + "workload/").status_code, 403)

        self.as_user(self.foreign_user, self.other)
        self.assertEqual(self.client.get(API + "workload/").status_code, 200)

    def test_suspended_membership_loses_workload(self):
        self.manager.status = CompanyMembership.Status.SUSPENDED
        self.manager.save(update_fields=["status"])
        self.as_user(self.manager_user, self.acme)
        self.assertEqual(self.client.get(API + "workload/").status_code, 403)


class QueryBudgetTests(APITestCase):
    """Query counts stay the same as projects, tasks and employees grow."""

    def setUp(self):
        self.company = make_company("Budget Co")
        enable_project_management(self.company)
        self.manager_user = make_user("budget-manager@budget.test")
        self.manager = make_membership(self.manager_user, self.company)
        grant(
            self.manager, "overview.view", "calendar.view", "reports.view", "workload.view",
            "projects.view_all", "tasks.view_all", "submissions.view_all",
        )
        self.today = company_today(self.company)
        self.index = 0
        self.grow(2)
        self.client.force_authenticate(user=self.manager_user, token={"company_id": self.company.pk})

    def grow(self, count):
        for _ in range(count):
            self.index += 1
            user = make_user(f"budget-{self.index}@budget.test")
            membership = make_membership(user, self.company)
            project = make_project(self.company, self.manager, code=f"BUD-{self.index}")
            add_member(project, membership, self.manager_user)
            for offset in range(2):
                make_task(
                    project, membership, title=f"Budget {self.index}-{offset}",
                    due_date=days_from(self.today, offset - 1),
                )

    def measure(self):
        project = Project.objects.filter(company=self.company).order_by("pk").first()
        paths = {
            "overview": ("overview/", {}),
            "project_progress": (f"projects/{project.pk}/progress/", {}),
            "calendar": ("calendar/", {"start": days_from(self.today, -7).isoformat(), "end": days_from(self.today, 20).isoformat()}),
            "workload": ("workload/", {"page_size": 100}),
            "report_project_progress": ("reports/project-progress/", {"page_size": 100}),
            "report_task_status": ("reports/task-status/", {"page_size": 100}),
            "report_employee_workload": ("reports/employee-workload/", {"page_size": 100}),
            "report_overdue": ("reports/overdue-tasks/", {"page_size": 100}),
            "report_submissions": ("reports/submissions/", {"page_size": 100}),
        }
        counts = {}
        for name, (path, params) in paths.items():
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(API + path, params)
            self.assertEqual(response.status_code, 200, name)
            counts[name] = len(ctx.captured_queries)
        return counts

    def test_read_endpoints_do_not_grow_with_projects_tasks_or_employees(self):
        baseline = self.measure()
        self.grow(10)
        after = self.measure()
        self.assertEqual(after, baseline)


class TaskScopeLabelTests(APITestCase):
    """Figures from a restricted caller are labelled as visible-task figures."""

    def setUp(self):
        self.company = make_company("Scope Label Co")
        enable_project_management(self.company)
        self.manager_user = make_user("scope-manager@label.test")
        self.employee_user = make_user("scope-employee@label.test")
        self.manager = make_membership(self.manager_user, self.company)
        self.employee = make_membership(self.employee_user, self.company)
        grant(self.manager, "overview.view", "reports.view", "projects.view_all", "tasks.view_all", "tasks.view_project")
        grant(self.employee, "overview.view", "reports.view", "projects.view_own", "tasks.view_own")
        self.today = company_today(self.company)
        self.project = make_project(self.company, self.manager, code="PRJ-LBL")
        add_member(self.project, self.employee, self.manager_user)
        make_task(self.project, self.employee, title="Mine", due_date=days_from(self.today, 1))
        make_task(self.project, self.manager, title="Managers", due_date=days_from(self.today, 1))

    def test_full_visibility_is_labelled_all(self):
        self.client.force_authenticate(user=self.manager_user, token={"company_id": self.company.pk})
        progress = self.client.get(API + f"projects/{self.project.pk}/progress/").data
        self.assertEqual(progress["task_scope"], "all")
        self.assertEqual(progress["tasks"]["total"], 2)

    def test_restricted_progress_is_labelled_visible_and_counts_only_visible_tasks(self):
        self.client.force_authenticate(user=self.employee_user, token={"company_id": self.company.pk})
        progress = self.client.get(API + f"projects/{self.project.pk}/progress/").data
        self.assertEqual(progress["task_scope"], "visible")
        self.assertEqual(progress["tasks"]["total"], 1)

    def test_restricted_overview_and_reports_are_labelled_visible(self):
        self.client.force_authenticate(user=self.employee_user, token={"company_id": self.company.pk})
        self.assertEqual(self.client.get(API + "overview/").data["task_scope"], "visible")
        self.assertEqual(self.client.get(API + "reports/task-status/").data["summary"]["task_scope"], "visible")
        self.assertEqual(self.client.get(API + "reports/project-progress/").data["task_scope"], "visible")
