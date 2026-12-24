"""Phase 3C refinements: management options, manage-only writes and action-only attendance.

Each test uses synthetic users and companies created inside the test database.
"""
from datetime import date

from django.test import TestCase

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.company_modules.models import CompanyModule
from apps.memberships.models import MembershipRole
from pulse_plugin_hrms.models import Department, Designation, Employee

from .test_hrms_leave_approval_flow import API, LeaveFlowFixtures


class PhaseThreeCRefinementTests(LeaveFlowFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.dept = Department.objects.create(company=self.company, name="Engineering", is_active=True)
        Department.objects.create(company=self.company, name="Retired", is_active=False)
        self.desig = Designation.objects.create(company=self.company, name="Engineer", is_active=True)
        self.inactive_person = Employee.objects.create(
            company=self.company, employee_number="INA-1", first_name="Ina", last_name="Former",
            joining_date=date(2025, 1, 1), employment_status=Employee.EmploymentStatus.INACTIVE,
        )
        self.other_company_dept = Department.objects.create(company=self.other_company, name="Other Dept", is_active=True)
        self.other_company_employee = Employee.objects.create(
            company=self.other_company, employee_number="OTHER-1", first_name="Olga", last_name="Outside",
            joining_date=date(2025, 1, 1),
        )

    def role_for(self, company, slug, codenames):
        role = CompanyRole.objects.create(company=company, name=slug.title(), slug=slug)
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(codename=codename, defaults={
                "name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
            RolePermission.objects.get_or_create(role=role, permission=permission)
        return role

    def user_with(self, email, codenames, company=None):
        company = company or self.company
        user = self.make_user(email, "Test", "User")
        membership = self.make_membership(user, company)
        role = self.role_for(company, email.split("@")[0], codenames)
        MembershipRole.objects.create(membership=membership, role=role)
        return user, membership

    def as_user(self, user, company=None):
        self.client.force_authenticate(user=user, token={"company_id": (company or self.company).id})

    # ---- management options -------------------------------------------

    def test_options_require_employee_manage(self):
        viewer, _ = self.user_with("viewer@example.com", ["hrms.department.view", "hrms.designation.view", "hrms.employee.view_all"])
        self.as_user(viewer)
        self.assertEqual(self.client.get(f"{API}management-options/").status_code, 403)
        plain_no_role = self.make_user("norole@example.com", "No", "Role")
        self.make_membership(plain_no_role, self.company)
        self.as_user(plain_no_role)
        self.assertEqual(self.client.get(f"{API}management-options/").status_code, 403)

    def test_options_contain_only_active_company_scoped_id_and_name(self):
        self.as_user(self.hr_user)
        response = self.client.get(f"{API}management-options/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(set(response.data), {"departments", "designations", "reporting_managers"})
        self.assertEqual(response.data["departments"], [{"id": self.dept.pk, "name": "Engineering"}])
        self.assertEqual(response.data["designations"], [{"id": self.desig.pk, "name": "Engineer"}])
        managers = {item["name"] for item in response.data["reporting_managers"]}
        self.assertTrue({"Mona Manager", "Riya Requester", "Pat Plain"} <= managers)
        self.assertNotIn("Ina Former", managers)
        self.assertNotIn("Olga Outside", managers)
        for group in response.data.values():
            for item in group:
                self.assertEqual(set(item), {"id", "name"})

    def test_options_are_scoped_to_the_requested_company(self):
        CompanyModule.objects.create(company=self.other_company, module_key="hrms", status=CompanyModule.Status.INSTALLED,
            is_enabled=True, installed_by=self.hr_user)
        outsider, _ = self.user_with("outsider@example.com", ["hrms.employee.manage"], company=self.other_company)
        self.as_user(outsider, company=self.other_company)
        response = self.client.get(f"{API}management-options/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([item["name"] for item in response.data["departments"]], ["Other Dept"])
        self.assertEqual([item["name"] for item in response.data["reporting_managers"]], ["Olga Outside"])

    def test_manage_only_user_creates_employee_without_read_grants(self):
        manager_only, _ = self.user_with("manage-only@example.com", ["hrms.employee.manage"])
        self.as_user(manager_only)
        self.assertEqual(self.client.get(f"{API}employees/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}management-options/").status_code, 200)
        response = self.client.post(f"{API}employees/", {
            "employee_number": "NEW-1", "first_name": "New", "last_name": "Hire",
            "joining_date": "2026-01-05", "department_id": self.dept.pk,
            "designation_id": self.desig.pk, "reporting_manager_id": self.manager.pk,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {"id", "created"})
        created = Employee.objects.get(company=self.company, employee_number="NEW-1")
        self.assertEqual((created.department, created.designation, created.reporting_manager),
            (self.dept, self.desig, self.manager))

    def test_cross_company_lookup_ids_are_rejected_on_write(self):
        manager_only, _ = self.user_with("writer@example.com", ["hrms.employee.manage"])
        self.as_user(manager_only)
        before = Employee.objects.filter(company=self.company).count()
        for payload in (
            {"department_id": self.other_company_dept.pk},
            {"reporting_manager_id": self.other_company_employee.pk},
        ):
            body = {"employee_number": f"X-{len(payload)}", "first_name": "Bad", "joining_date": "2026-01-05", **payload}
            response = self.client.post(f"{API}employees/", body, format="json")
            self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Employee.objects.filter(company=self.company).count(), before)

    # ---- action-only attendance ----------------------------------------

    def test_action_only_user_checks_in_and_out_without_history_reads(self):
        MembershipRole.objects.filter(membership=self.requester_membership).delete()
        role = self.make_role("action-only", ["hrms.attendance.check_in", "hrms.attendance.check_out"])
        MembershipRole.objects.create(membership=self.requester_membership, role=role)
        self.as_user(self.requester_user)

        self.assertEqual(self.client.get(f"{API}attendance/me/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}attendance/").status_code, 403)

        check_in = self.client.post(f"{API}attendance/check-in/", {}, format="json")
        self.assertIn(check_in.status_code, (200, 201), check_in.data)
        self.assertEqual(set(check_in.data), {"id", "status", "check_in_at"})

        check_out = self.client.post(f"{API}attendance/check-out/", {}, format="json")
        self.assertIn(check_out.status_code, (200, 201), check_out.data)
        self.assertEqual(set(check_out.data), {"id", "status", "check_out_at"})

    def test_check_in_only_user_cannot_check_out(self):
        MembershipRole.objects.filter(membership=self.requester_membership).delete()
        role = self.make_role("check-in-only", ["hrms.attendance.check_in"])
        MembershipRole.objects.create(membership=self.requester_membership, role=role)
        self.as_user(self.requester_user)
        self.assertEqual(self.client.post(f"{API}attendance/check-out/", {}, format="json").status_code, 403)
