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


class HRMSEmployeeEditTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="hr-edit@example.com", password="TestPassword123!", first_name="Riya", last_name="HR"
        )
        self.company = Company.objects.create(
            name="Edit Co", industry="Technology", business_email="edit@example.com",
            phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345",
            country="India", status=Company.Status.ACTIVE,
        )
        self.membership = CompanyMembership.objects.create(
            user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE,
        )
        ModuleCatalog.objects.create(
            key="hrms", name="HRMS", description="HRMS", version="1.0",
            status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False,
        )
        CompanyModule.objects.create(
            company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED,
            is_enabled=True, installed_by=self.user,
        )
        role = CompanyRole.objects.create(company=self.company, name="HR", slug="hr")
        MembershipRole.objects.create(membership=self.membership, role=role)
        for codename in ("hrms.employee.view", "hrms.employee.manage"):
            permission, _ = Permission.objects.get_or_create(
                codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True},
            )
            RolePermission.objects.get_or_create(role=role, permission=permission)

        self.department = Department.objects.create(company=self.company, name="Engineering")
        self.designation = Designation.objects.create(company=self.company, name="Engineer")
        self.employee = Employee.objects.create(
            company=self.company, employee_number="EMP-1", first_name="Asha", last_name="Rao",
            joining_date=date(2026, 1, 1), department=self.department,
        )
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})
        self.url = f"/api/plugins/hrms/employees/{self.employee.id}/"

    def test_partial_patch_without_membership_field_succeeds(self):
        response = self.client.patch(self.url, {"joining_date": "2026-03-01"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(str(self.employee.joining_date), "2026-03-01")
        self.assertEqual(self.employee.department, self.department)

    def test_employee_number_cannot_be_changed(self):
        response = self.client.patch(self.url, {"employee_number": "EMP-2"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("employee_number", response.data)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.employee_number, "EMP-1")

    def test_full_edit_updates_all_create_fields(self):
        response = self.client.patch(self.url, {
            "employee_number": "EMP-1",
            "first_name": "Asha",
            "last_name": "Menon",
            "joining_date": "2026-02-01",
            "department_id": self.department.id,
            "designation_id": self.designation.id,
            "employment_status": "inactive",
        }, format="json")

        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.last_name, "Menon")
        self.assertEqual(self.employee.designation, self.designation)
        self.assertEqual(self.employee.employment_status, "inactive")
