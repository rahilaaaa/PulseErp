from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import Department, Designation, Employee


class HRMSEmployeeManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="hr@example.com", password="TestPassword123!", first_name="Riya", last_name="HR"
        )
        self.other_user = User.objects.create_user(
            email="other@example.com", password="TestPassword123!", first_name="Other", last_name="User"
        )
        self.company = self.company_factory("One")
        self.other_company = self.company_factory("Two")
        self.membership = self.membership_factory(self.user, self.company)
        self.other_membership = self.membership_factory(self.other_user, self.company)
        self.foreign_membership = self.membership_factory(self.user, self.other_company)
        self.catalog = ModuleCatalog.objects.create(
            key="hrms", name="HRMS", description="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True, requires_subscription=False,
        )
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=self.user)
        self.role = CompanyRole.objects.create(company=self.company, name="HR", slug="hr")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        self.grant("hrms.employee.view")
        self.grant("hrms.employee.manage")
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def company_factory(self, suffix):
        return Company.objects.create(
            name=f"Company {suffix}", industry="Technology", business_email=f"{suffix.lower()}@example.com",
            phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345",
            country="India", status=Company.Status.ACTIVE,
        )

    def membership_factory(self, user, company):
        return CompanyMembership.objects.create(user=user, company=company, status=CompanyMembership.Status.ACTIVE)

    def grant(self, codename):
        permission, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True},
        )
        RolePermission.objects.get_or_create(role=self.role, permission=permission)

    def test_create_with_membership_and_without_membership(self):
        response = self.client.post("/api/plugins/hrms/employees/", {
            "membership_id": self.other_membership.id, "employee_number": "EMP-001", "joining_date": "2026-01-01",
            "department_id": None, "designation_id": None,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["email"], self.other_user.email)

        response = self.client.post("/api/plugins/hrms/employees/", {
            "employee_number": "EMP-002", "first_name": "No", "last_name": "Login", "joining_date": "2026-01-02",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data["membership_id"])

    def test_duplicate_number_and_membership_are_rejected(self):
        Employee.objects.create(company=self.company, membership=self.other_membership, employee_number="EMP-001", first_name="Other", joining_date=date(2026, 1, 1))
        duplicate = self.client.post("/api/plugins/hrms/employees/", {"employee_number": "EMP-001", "first_name": "New", "joining_date": "2026-01-01"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        duplicate_membership = self.client.post("/api/plugins/hrms/employees/", {"membership_id": self.other_membership.id, "employee_number": "EMP-002", "joining_date": "2026-01-01"}, format="json")
        self.assertEqual(duplicate_membership.status_code, 400)

    def test_foreign_relationships_are_rejected(self):
        department = Department.objects.create(company=self.other_company, name="Foreign")
        designation = Designation.objects.create(company=self.other_company, name="Foreign")
        payload = {"membership_id": self.foreign_membership.id, "employee_number": "EMP-001", "joining_date": "2026-01-01", "department_id": department.id, "designation_id": designation.id}
        response = self.client.post("/api/plugins/hrms/employees/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_self_access_and_company_scope(self):
        employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-001", first_name="Riya", last_name="HR", joining_date=date(2026, 1, 1))
        response = self.client.get("/api/plugins/hrms/employees/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], employee.id)
        foreign_employee = Employee.objects.create(company=self.other_company, employee_number="FOREIGN", first_name="Foreign", joining_date=date(2026, 1, 1))
        response = self.client.get(f"/api/plugins/hrms/employees/{foreign_employee.id}/")
        self.assertEqual(response.status_code, 404)

    def test_disabled_module_blocks_employee_api(self):
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        response = self.client.get("/api/plugins/hrms/employees/")
        self.assertEqual(response.status_code, 403)
