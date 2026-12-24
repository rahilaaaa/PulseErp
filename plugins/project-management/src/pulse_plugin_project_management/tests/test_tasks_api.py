from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_project_management.models import Project, Task, TaskAssignmentHistory


class TaskAPITests(APITestCase):
    def setUp(self):
        self.company = self.create_company("Task One")
        self.other_company = self.create_company("Task Two")
        self.manager = User.objects.create_user(email="manager@tasks.test", password="secret")
        self.assignee = User.objects.create_user(email="assignee@tasks.test", password="secret")
        self.second_assignee = User.objects.create_user(email="second@tasks.test", password="secret")
        self.auditor = User.objects.create_user(email="auditor@tasks.test", password="secret")
        self.other_user = User.objects.create_user(email="other@tasks.test", password="secret")
        self.manager_membership = self.membership(self.manager, self.company)
        self.assignee_membership = self.membership(self.assignee, self.company)
        self.second_membership = self.membership(self.second_assignee, self.company)
        self.auditor_membership = self.membership(self.auditor, self.company)
        self.other_membership = self.membership(self.other_user, self.other_company)
        ModuleCatalog.objects.create(key="project_management", name="Project Management", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True)
        for company in (self.company, self.other_company):
            CompanyModule.objects.create(company=company, module_key="project_management", status=CompanyModule.Status.INSTALLED, is_enabled=True)
        for permission in (
            "projects.create", "projects.change_status", "projects.manage_assigned", "projects.view_all",
            "members.manage", "members.view", "tasks.view_own", "tasks.view_project", "tasks.view_all",
            "tasks.create", "tasks.assign", "tasks.reassign", "tasks.update", "tasks.update_own_status",
            "tasks.cancel", "tasks.reopen", "board.view",
        ):
            self.grant(self.manager_membership, f"project_management.{permission}")
        self.grant(self.assignee_membership, "project_management.tasks.view_own")
        self.grant(self.assignee_membership, "project_management.tasks.update_own_status")
        self.project = Project.objects.create(
            company=self.company, code="PRJ-TEST", name="ERP Development", status=Project.Status.ACTIVE,
            manager=self.manager_membership, manager_membership_id_snapshot=self.manager_membership.pk,
        )
        from pulse_plugin_project_management.repositories import add_project_member
        add_project_member(project=self.project, membership=self.manager_membership, actor=self.manager)
        add_project_member(project=self.project, membership=self.assignee_membership, actor=self.manager)
        self.client.force_authenticate(user=self.manager, token={"company_id": self.company.pk})

    def create_company(self, name):
        return Company.objects.create(name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@pulse.test", phone="+911234567890", address_line_1="1 Task Road", city="Kannur", state="Kerala", postal_code="670001", country="India", status=Company.Status.ACTIVE)

    def membership(self, user, company):
        return CompanyMembership.objects.create(user=user, company=company, role=CompanyMembership.Role.MEMBER, status=CompanyMembership.Status.ACTIVE)

    def grant(self, membership, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "project_management", "source": Permission.Source.PLUGIN, "is_active": True})
        role, _ = CompanyRole.objects.get_or_create(company=membership.company, slug=f"task-{membership.pk}", defaults={"name": f"Task role {membership.pk}"})
        MembershipRole.objects.get_or_create(membership=membership, role=role)
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def create_task(self, assignee=None):
        return self.client.post("/api/plugins/project-management/projects/" + str(self.project.pk) + "/tasks/", {
            "title": "Develop Login API", "priority": "high", "assignee_membership_id": assignee or self.assignee_membership.pk,
        }, format="json")

    def test_create_requires_project_member_assignee_and_active_project(self):
        response = self.create_task()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["status"], Task.Status.TODO)
        self.project.status = Project.Status.PLANNED
        self.project.save(update_fields=["status"])
        response = self.create_task()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_own_visibility_start_and_no_direct_completion(self):
        created = self.create_task()
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        task_url = f"/api/plugins/project-management/tasks/{created.data['id']}/"
        direct_complete = self.client.patch(task_url, {"status": "completed"}, format="json")
        self.assertEqual(direct_complete.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=self.assignee, token={"company_id": self.company.pk})
        self.assertEqual(self.client.get("/api/plugins/project-management/tasks/?mine=true").data["count"], 1)
        detail = self.client.patch(task_url, {"status": "completed"}, format="json")
        self.assertEqual(detail.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(task_url + "start/").status_code, status.HTTP_200_OK)
        task = Task.objects.get(pk=created.data["id"])
        self.assertEqual(task.status, Task.Status.IN_PROGRESS)
        self.client.force_authenticate(user=self.other_user, token={"company_id": self.other_company.pk})
        self.assertEqual(self.client.get(task_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_member_removal_is_blocked_until_open_task_reassigned_or_cancelled(self):
        created = self.create_task()
        url = f"/api/plugins/project-management/projects/{self.project.pk}/members/{self.assignee_membership.pk}/"
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_400_BAD_REQUEST)
        task_url = f"/api/plugins/project-management/tasks/{created.data['id']}/"
        self.client.post(task_url + "cancel/")
        reopened = self.client.post(task_url + "reopen/")
        self.assertEqual(reopened.status_code, status.HTTP_200_OK, reopened.data)
        self.assertEqual(reopened.data["status"], Task.Status.TODO)
        self.client.post(task_url + "cancel/")
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)

    def test_view_all_does_not_automatically_grant_write(self):
        created = self.create_task()
        self.client.force_authenticate(user=self.assignee, token={"company_id": self.company.pk})
        self.assertEqual(self.client.get("/api/plugins/project-management/tasks/").data["count"], 1)
        self.assertEqual(self.client.patch(f"/api/plugins/project-management/tasks/{created.data['id']}/", {"title": "Changed"}, format="json").status_code, status.HTTP_403_FORBIDDEN)

    def test_reassignment_is_scoped_and_history_is_preserved(self):
        created = self.create_task()
        response = self.client.post(
            f"/api/plugins/project-management/tasks/{created.data['id']}/reassign/",
            {"assignee_membership_id": self.manager_membership.pk}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        history = TaskAssignmentHistory.objects.filter(task_id=created.data["id"]).order_by("assigned_at", "pk")
        self.assertEqual(history.count(), 2)
        self.assertEqual(history.last().from_membership_id_snapshot, self.assignee_membership.pk)
        self.assertEqual(history.last().to_membership_id_snapshot, self.manager_membership.pk)

    def test_progress_excludes_cancelled_tasks_and_does_not_auto_complete_project(self):
        completed = self.create_task()
        cancelled = self.create_task()
        Task.objects.filter(pk=completed.data["id"]).update(status=Task.Status.COMPLETED)
        Task.objects.filter(pk=cancelled.data["id"]).update(status=Task.Status.CANCELLED)
        summary = self.client.get(f"/api/plugins/project-management/projects/{self.project.pk}/tasks/?summary_only=true")
        self.assertEqual(summary.status_code, status.HTTP_200_OK, summary.data)
        self.assertEqual(summary.data["progress_percent"], 100)
        self.assertEqual(summary.data["total_non_cancelled"], 1)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.ACTIVE)

    def test_closed_projects_reject_task_edits_and_cancellation(self):
        created = self.create_task()
        self.project.status = Project.Status.ARCHIVED
        self.project.save(update_fields=["status"])
        task_url = f"/api/plugins/project-management/tasks/{created.data['id']}/"
        edit = self.client.patch(task_url, {"title": "Changed"}, format="json")
        self.assertEqual(edit.status_code, status.HTTP_400_BAD_REQUEST)
        cancel = self.client.post(task_url + "cancel/")
        self.assertEqual(cancel.status_code, status.HTTP_404_NOT_FOUND)

    def test_own_project_and_company_task_scopes_remain_distinct(self):
        own_task = self.create_task()
        # Keep the manager on project scope so company-wide visibility is
        # independently exercised by the auditor role below.
        manager_view_all = Permission.objects.get(codename="project_management.tasks.view_all")
        MembershipRole.objects.filter(membership=self.manager_membership).delete()
        RolePermission.objects.filter(permission=manager_view_all).exclude(
            role__company=self.other_company
        ).delete()
        # Restore the manager's other test permissions while omitting view_all.
        for permission in (
            "projects.create", "projects.change_status", "projects.manage_assigned", "projects.view_all",
            "members.manage", "members.view", "tasks.view_own", "tasks.view_project", "tasks.create",
            "tasks.assign", "tasks.reassign", "tasks.update", "tasks.update_own_status", "tasks.cancel",
            "tasks.reopen", "board.view",
        ):
            self.grant(self.manager_membership, f"project_management.{permission}")
        self.grant(self.auditor_membership, "project_management.tasks.view_all")
        second_project = Project.objects.create(
            company=self.company, code="PRJ-SECOND", name="Separate Project",
            status=Project.Status.ACTIVE, manager=self.second_membership,
            manager_membership_id_snapshot=self.second_membership.pk,
        )
        from pulse_plugin_project_management.repositories import add_project_member, create_task
        add_project_member(project=second_project, membership=self.second_membership, actor=self.second_assignee)
        second_task = create_task(
            project=second_project, actor=self.second_assignee, actor_membership=self.second_membership,
            assignee=self.second_membership,
            data={"code": "TSK-SECOND", "title": "Separate project task", "priority": "low"},
        )
        # Manager access is limited to managed/participating projects.
        manager_tasks = self.client.get("/api/plugins/project-management/tasks/")
        self.assertEqual(manager_tasks.status_code, status.HTTP_200_OK, manager_tasks.data)
        self.assertEqual(manager_tasks.data["count"], 1)
        self.assertEqual(manager_tasks.data["results"][0]["id"], str(own_task.data["id"]))

        self.client.force_authenticate(user=self.assignee, token={"company_id": self.company.pk})
        own_tasks = self.client.get("/api/plugins/project-management/tasks/?mine=true")
        self.assertEqual(own_tasks.status_code, status.HTTP_200_OK, own_tasks.data)
        self.assertEqual(own_tasks.data["count"], 1)
        self.assertEqual(own_tasks.data["results"][0]["id"], str(own_task.data["id"]))

        self.client.force_authenticate(user=self.auditor, token={"company_id": self.company.pk})
        all_company_tasks = self.client.get("/api/plugins/project-management/tasks/")
        self.assertEqual(all_company_tasks.status_code, status.HTTP_200_OK, all_company_tasks.data)
        self.assertEqual(all_company_tasks.data["count"], 2)
        self.assertEqual(self.client.patch(
            f"/api/plugins/project-management/tasks/{second_task.pk}/", {"title": "Unauthorized"}, format="json",
        ).status_code, status.HTTP_403_FORBIDDEN)

        self.grant(self.other_membership, "project_management.tasks.view_all")
        from pulse_plugin_project_management.repositories import add_project_member
        other_project = Project.objects.create(
            company=self.other_company, code="PRJ-OTHER", name="Other Company Project",
            status=Project.Status.ACTIVE, manager=self.other_membership,
            manager_membership_id_snapshot=self.other_membership.pk,
        )
        add_project_member(project=other_project, membership=self.other_membership, actor=self.other_user)
        other_task = create_task(
            project=other_project, actor=self.other_user, actor_membership=self.other_membership,
            assignee=self.other_membership,
            data={"code": "TSK-OTHER", "title": "Isolated task", "priority": "medium"},
        )
        self.client.force_authenticate(user=self.other_user, token={"company_id": self.other_company.pk})
        self.assertEqual(self.client.get("/api/plugins/project-management/tasks/").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/plugins/project-management/tasks/{own_task.data['id']}/").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(f"/api/plugins/project-management/tasks/{other_task.pk}/").status_code, status.HTTP_200_OK)
