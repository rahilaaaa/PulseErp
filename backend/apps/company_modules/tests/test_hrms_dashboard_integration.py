from datetime import UTC, date, datetime
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday, Employee, LeaveRequest, LeaveType


class HRMSDashboardIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="dashboard@example.com", password="TestPassword123!", first_name="Dashboard", last_name="User")
        self.company = Company.objects.create(name="Dashboard Co", industry="Technology", business_email="dashboard@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE, timezone="Asia/Kolkata")
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        ModuleCatalog.objects.create(key="hrms", name="HRMS", description="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False)
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=self.user)
        self.role = CompanyRole.objects.create(company=self.company, name="Dashboard", slug="dashboard")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-1", first_name="Dashboard", joining_date=date(2026, 1, 1))
        self.leave_type = LeaveType.objects.create(company=self.company, name="Casual", annual_allocation="10.00")
        self.grant("hrms.employee.view")
        self.grant("hrms.attendance.view")
        self.grant("hrms.leave.view")
        self.grant("hrms.holiday.view")
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def grant(self, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.get_or_create(role=self.role, permission=permission)

    def test_dashboard_returns_only_authorized_self_service_widgets(self):
        CompanyHoliday.objects.create(company=self.company, date=date(2026, 12, 25), name="Holiday")
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile", response.data["widgets"])
        self.assertIn("attendance", response.data["widgets"])
        self.assertIn("leave", response.data["widgets"])
        self.assertIn("holidays", response.data["widgets"])
        self.assertNotIn("hr", response.data["widgets"])
        self.assertEqual(response.data["timezone"], "Asia/Kolkata")

    def test_attendance_actions_do_not_require_view_or_expose_history(self):
        RolePermission.objects.filter(role=self.role).delete()
        self.grant("hrms.attendance.check_in")
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data["widgets"]), {"attendance"})
        self.assertTrue(response.data["widgets"]["attendance"]["can_check_in"])
        self.assertFalse(response.data["widgets"]["attendance"]["can_view"])
        self.assertIsNone(response.data["widgets"]["attendance"]["record"])

    def test_check_out_without_view_exposes_only_action(self):
        RolePermission.objects.filter(role=self.role).delete()
        self.grant("hrms.attendance.check_out")
        now = datetime(2026, 3, 31, 20, tzinfo=UTC)
        AttendanceRecord.objects.create(company=self.company, employee=self.employee,
            attendance_date=date(2026, 4, 1), check_in_at=now)
        with patch("django.utils.timezone.now", return_value=now):
            response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        attendance = response.data["widgets"]["attendance"]
        self.assertTrue(attendance["can_check_out"])
        self.assertFalse(attendance["can_check_in"])
        self.assertFalse(attendance["can_view"])
        self.assertIsNone(attendance["record"])

    def test_missing_employee_has_no_personal_widgets(self):
        self.employee.delete()
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["has_active_employee"])
        self.assertNotIn("attendance", response.data["widgets"])
        self.assertNotIn("leave", response.data["widgets"])

    def test_membership_without_permissions_has_empty_dashboard(self):
        RolePermission.objects.filter(role=self.role).delete()
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["widgets"], {})

    def test_dashboard_hr_summary_requires_management_permissions(self):
        self.grant("hrms.employee.manage")
        self.grant("hrms.attendance.manage")
        self.grant("hrms.leave.decide")
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["widgets"]["hr"]["total_active_employees"], 1)
        self.assertEqual(response.data["widgets"]["hr"]["pending_leave_requests"], 0)

    def test_dashboard_combines_company_attendance_and_team_employee_and_leave_totals(self):
        self.grant("hrms.attendance.manage")
        self.grant("hrms.leave.decide")
        today = date(2026, 4, 1)
        instant = datetime(2026, 3, 31, 20, tzinfo=UTC)
        report = Employee.objects.create(
            company=self.company, reporting_manager=self.employee,
            employee_number="REPORT", first_name="Report", joining_date=today,
        )
        future_report = Employee.objects.create(
            company=self.company, reporting_manager=self.employee,
            employee_number="FUTURE", first_name="Future", joining_date=date(2026, 4, 2),
        )
        for employee in (self.employee, report, future_report):
            LeaveRequest.objects.create(
                company=self.company, employee=employee, leave_type=self.leave_type,
                start_date=today, end_date=today, duration="1.00", reason="Test",
            )
            AttendanceRecord.objects.create(
                company=self.company, employee=employee, attendance_date=today, check_in_at=instant,
                check_out_at=instant.replace(hour=21) if employee == report else None,
            )

        with patch("django.utils.timezone.now", return_value=instant):
            response = self.client.get("/api/plugins/hrms/dashboard/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["date"], today)
        self.assertEqual(response.data["widgets"]["hr"], {
            "present_employees": 2, "incomplete_attendance": 1,
        })
        self.assertEqual(response.data["widgets"]["team"], {
            "total_active_employees": 1, "pending_leave_requests": 2, "pending_leave_approvals": 2,
        })

    def test_dashboard_is_blocked_when_hrms_is_disabled(self):
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)

    def test_dashboard_preserves_free_installation_when_catalog_becomes_paid(self):
        ModuleCatalog.objects.filter(key="hrms").update(requires_subscription=True)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile", response.data["widgets"])

    def test_paid_installation_without_subscription_is_blocked_even_when_catalog_is_free(self):
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(
            entitlement_type=CompanyModule.EntitlementType.PAID,
        )
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)


class HRMSTimezoneConfigurationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="timezone@example.com", password="TestPassword123!")
        self.company = Company.objects.create(name="Timezone Co", industry="Technology", business_email="timezone@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        self.role = CompanyRole.objects.create(company=self.company, name="Admin", slug="admin")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        permission, _ = Permission.objects.get_or_create(codename="company.settings.update", defaults={"name": "Company settings update", "module_key": "company", "source": Permission.Source.CORE, "is_active": True})
        RolePermission.objects.create(role=self.role, permission=permission)
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def test_valid_timezone_is_saved_and_invalid_timezone_is_rejected(self):
        valid = self.client.patch("/api/companies/profile/", {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(valid.status_code, 200)
        self.company.refresh_from_db()
        self.assertEqual(self.company.timezone, "Asia/Kolkata")
        invalid = self.client.patch("/api/companies/profile/", {"timezone": "Not/AZone"}, format="json")
        self.assertEqual(invalid.status_code, 400)

    def test_timezone_update_requires_company_settings_permission(self):
        RolePermission.objects.all().delete()
        response = self.client.patch("/api/companies/profile/", {"timezone": "Asia/Kolkata"}, format="json")
        self.assertEqual(response.status_code, 403)
