from datetime import date
from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import AttendanceCorrection, AttendanceRecord, Employee


class HRMSAttendanceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="employee@example.com", password="TestPassword123!", first_name="Asha", last_name="User")
        self.other_user = User.objects.create_user(email="other@example.com", password="TestPassword123!", first_name="Other", last_name="User")
        self.company = self.company_factory("A")
        self.other_company = self.company_factory("B")
        self.membership = self.membership_factory(self.user, self.company)
        self.other_membership = self.membership_factory(self.other_user, self.company)
        self.foreign_membership = self.membership_factory(self.user, self.other_company)
        self.catalog = ModuleCatalog.objects.create(key="hrms", name="HRMS", description="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False)
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=self.user)
        self.role = CompanyRole.objects.create(company=self.company, name="Employee", slug="employee")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        for codename in ("hrms.attendance.view", "hrms.attendance.check_in", "hrms.attendance.check_out"):
            self.grant(codename)
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-001", first_name="Asha", joining_date=date(2026, 1, 1))
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def company_factory(self, suffix):
        return Company.objects.create(name=f"Company {suffix}", industry="Technology", business_email=f"{suffix}@example.com", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)

    def membership_factory(self, user, company):
        return CompanyMembership.objects.create(user=user, company=company, status=CompanyMembership.Status.ACTIVE)

    def grant(self, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.get_or_create(role=self.role, permission=permission)

    def test_check_in_and_check_out(self):
        response = self.client.post("/api/plugins/hrms/attendance/check-in/", {}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "incomplete")
        duplicate = self.client.post("/api/plugins/hrms/attendance/check-in/", {}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        response = self.client.post("/api/plugins/hrms/attendance/check-out/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "present")
        duplicate = self.client.post("/api/plugins/hrms/attendance/check-out/", {}, format="json")
        self.assertEqual(duplicate.status_code, 400)

    def test_check_in_uses_company_local_attendance_date_and_ignores_client_employee_id(self):
        self.company.timezone = "Asia/Kolkata"
        self.company.save(update_fields=["timezone", "updated_at"])
        instant = datetime(2026, 1, 1, 20, 0, tzinfo=dt_timezone.utc)
        with patch("pulse_plugin_hrms.services.attendance.timezone.now", return_value=instant):
            response = self.client.post("/api/plugins/hrms/attendance/check-in/", {"employee_id": 999999}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["attendance_date"], "2026-01-02")

    def test_self_history_is_scoped_and_paginated(self):
        record = AttendanceRecord.objects.create(company=self.company, employee=self.employee, check_in_at="2026-01-02T09:00:00Z", attendance_date=date(2026, 1, 2))
        response = self.client.get("/api/plugins/hrms/attendance/me/?date_from=2026-01-01&date_to=2026-01-03")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], record.id)
        invalid = self.client.get("/api/plugins/hrms/attendance/me/?date_from=not-a-date")
        self.assertEqual(invalid.status_code, 400)

    def test_correction_requires_reason_and_is_audited(self):
        record = AttendanceRecord.objects.create(company=self.company, employee=self.employee, check_in_at="2026-01-02T09:00:00Z", attendance_date=date(2026, 1, 2))
        self.grant("hrms.attendance.manage")
        missing_reason = self.client.patch(f"/api/plugins/hrms/attendance/{record.id}/correct/", {"check_in_at": "2026-01-02T08:30:00Z", "check_out_at": "2026-01-02T17:00:00Z"}, format="json")
        self.assertEqual(missing_reason.status_code, 400)

        response = self.client.patch(f"/api/plugins/hrms/attendance/{record.id}/correct/", {"check_in_at": "2026-01-02T08:30:00Z", "check_out_at": "2026-01-02T17:00:00Z", "reason": "Manager correction"}, format="json")
        self.assertEqual(response.status_code, 200)
        correction = AttendanceCorrection.objects.get(attendance=record)
        self.assertEqual(correction.actor_id, self.user.id)
        self.assertEqual(correction.reason, "Manager correction")
        self.assertEqual(AttendanceRecord.objects.get(pk=record.id).status, AttendanceRecord.Status.PRESENT)

    def test_company_isolation_and_module_access(self):
        foreign_employee = Employee.objects.create(company=self.other_company, membership=self.foreign_membership, employee_number="FOREIGN", first_name="Foreign", joining_date=date(2026, 1, 1))
        foreign_record = AttendanceRecord.objects.create(company=self.other_company, employee=foreign_employee, check_in_at="2026-01-02T09:00:00Z", attendance_date=date(2026, 1, 2))
        response = self.client.get(f"/api/plugins/hrms/attendance/{foreign_record.id}/")
        self.assertEqual(response.status_code, 404)
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        response = self.client.post("/api/plugins/hrms/attendance/check-in/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_history_survives_termination_and_membership_suspension(self):
        record = AttendanceRecord.objects.create(company=self.company, employee=self.employee, check_in_at="2026-01-02T09:00:00Z", attendance_date=date(2026, 1, 2))
        self.employee.employment_status = Employee.EmploymentStatus.TERMINATED
        self.employee.save(update_fields=["employment_status", "updated_at"])
        self.membership.status = CompanyMembership.Status.SUSPENDED
        self.membership.save(update_fields=["status", "updated_at"])
        self.assertTrue(AttendanceRecord.objects.filter(pk=record.pk).exists())
