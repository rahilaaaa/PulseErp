from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import (

    CompanyHoliday, Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveRequestHistory, LeaveType,
)


def _next_monday_on_or_after(days_ahead):
    target = date.today() + timedelta(days=days_ahead)
    return target + timedelta(days=(7 - target.weekday()) % 7)


# The original fixtures used December 2026 (starting Monday 7 Dec).
# Dates are shifted to a future Monday so tests keep their weekday
# pattern and do not expire. leave_day(7) is the base Monday.
BASE_MONDAY = _next_monday_on_or_after(60)


def leave_day(december_day):
    return BASE_MONDAY + timedelta(days=int(december_day) - 7)


class HRMSLeaveManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(email="leave@example.com", password="TestPassword123!", first_name="Leave", last_name="User")
        self.approver = User.objects.create_user(email="approver@example.com", password="TestPassword123!", first_name="Approver", last_name="User")
        self.company = self.company_factory("A")
        self.other_company = self.company_factory("B")
        self.membership = self.membership_factory(self.user, self.company)
        self.approver_membership = self.membership_factory(self.approver, self.company)
        self.foreign_membership = self.membership_factory(self.user, self.other_company)
        self.catalog = ModuleCatalog.objects.create(key="hrms", name="HRMS", description="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False)
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED, is_enabled=True, installed_by=self.user)
        self.role = CompanyRole.objects.create(company=self.company, name="HR", slug="hr")
        MembershipRole.objects.create(membership=self.membership, role=self.role)
        MembershipRole.objects.create(membership=self.approver_membership, role=self.role)
        for codename in ("hrms.leave.view", "hrms.leave.request", "hrms.leave.decide", "hrms.leave.manage", "hrms.holiday.view", "hrms.holiday.manage"):
            self.grant(codename)
        self.manager_employee = Employee.objects.create(company=self.company, membership=self.approver_membership, employee_number="MGR-001", first_name="Manager", joining_date=date(2025, 1, 1))
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-001", first_name="Leave", joining_date=date(2026, 1, 1), reporting_manager=self.manager_employee)
        self.leave_type = LeaveType.objects.create(company=self.company, name="Casual Leave", annual_allocation="10.00")
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})

    def company_factory(self, suffix):
        return Company.objects.create(name=f"Company {suffix}", industry="Technology", business_email=f"leave{suffix}@example.com", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)

    def membership_factory(self, user, company):
        return CompanyMembership.objects.create(user=user, company=company, status=CompanyMembership.Status.ACTIVE)

    def grant(self, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename, defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.get_or_create(role=self.role, permission=permission)

    def create_request(self, **overrides):
        payload = {"leave_type_id": self.leave_type.id, "start_date": leave_day(7).isoformat(), "end_date": leave_day(11).isoformat(), "reason": "Personal work"}
        payload.update(overrides)
        return self.client.post("/api/plugins/hrms/leave/requests/", payload, format="json")

    def test_leave_type_is_company_scoped_and_duplicate_names_rejected(self):
        duplicate = self.client.post("/api/plugins/hrms/leave/types/", {"name": "casual leave", "annual_allocation": "5.00"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        foreign = LeaveType.objects.create(company=self.other_company, name="Casual Leave", annual_allocation="5.00")
        self.assertNotEqual(foreign.company_id, self.company.id)

    def test_duration_balance_and_client_duration_are_backend_controlled(self):
        response = self.create_request(duration="99.00")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["duration"], "5.00")
        balance = LeaveBalance.objects.get(employee=self.employee, leave_type=self.leave_type)
        self.assertEqual(balance.pending_days, 5)
        self.assertEqual(balance.available_days, 5)

    def test_weekend_and_holiday_exclusion_and_half_day(self):
        CompanyHoliday.objects.create(company=self.company, date=leave_day(9), name="Company day")
        response = self.create_request(start_date=leave_day(7).isoformat(), end_date=leave_day(11).isoformat())
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["duration"], "4.00")
        half_day = self.create_request(start_date=leave_day(14).isoformat(), end_date=leave_day(14).isoformat(), is_half_day=True, half_day_period="morning")
        self.assertEqual(half_day.status_code, 201)
        self.assertEqual(half_day.data["duration"], "0.50")

    def test_approval_rejection_and_history(self):
        request = self.create_request()
        self.assertEqual(request.status_code, 201)
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})
        self_approve = self.client.post(f"/api/plugins/hrms/leave/requests/{request.data['id']}/approve/", {}, format="json")
        self.assertEqual(self_approve.status_code, 400)
        self.client.force_authenticate(user=self.approver, token={"company_id": self.company.id})
        approved = self.client.post(f"/api/plugins/hrms/leave/requests/{request.data['id']}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], "approved")
        self.assertEqual(LeaveRequestHistory.objects.filter(leave_request_id=request.data["id"]).count(), 2)
        decision_history = LeaveRequestHistory.objects.filter(leave_request_id=request.data["id"]).order_by("created_at").last()
        self.assertEqual(decision_history.previous_status, "pending")
        self.assertEqual(decision_history.new_status, "approved")
        decided_again = self.client.post(f"/api/plugins/hrms/leave/requests/{request.data['id']}/reject/", {"comment": "Too late"}, format="json")
        self.assertEqual(decided_again.status_code, 400)

    def test_rejection_requires_comment_and_pending_cancellation_releases_balance(self):
        request = self.create_request()
        self.client.force_authenticate(user=self.approver, token={"company_id": self.company.id})
        rejection = self.client.post(f"/api/plugins/hrms/leave/requests/{request.data['id']}/reject/", {}, format="json")
        self.assertEqual(rejection.status_code, 400)
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.id})
        cancelled = self.client.post(f"/api/plugins/hrms/leave/requests/{request.data['id']}/cancel/", {}, format="json")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.data["status"], "cancelled")
        balance = LeaveBalance.objects.get(employee=self.employee, leave_type=self.leave_type)
        self.assertEqual(balance.pending_days, 0)

    def test_overlap_insufficient_balance_and_inactive_type_are_rejected(self):
        first = self.create_request()
        self.assertEqual(first.status_code, 201)
        overlap = self.create_request(start_date=leave_day(9).isoformat(), end_date=leave_day(10).isoformat())
        self.assertEqual(overlap.status_code, 400)
        limited_type = LeaveType.objects.create(company=self.company, name="Limited Leave", annual_allocation="1.00")
        insufficient = self.create_request(leave_type_id=limited_type.id, start_date=leave_day(14).isoformat(), end_date=leave_day(18).isoformat())
        self.assertEqual(insufficient.status_code, 400)
        self.leave_type.is_active = False
        self.leave_type.save(update_fields=["is_active", "updated_at"])
        inactive = self.create_request(start_date=leave_day(21).isoformat(), end_date=leave_day(21).isoformat())
        self.assertEqual(inactive.status_code, 400)

    def test_tenant_isolation_and_module_access(self):
        foreign_employee = Employee.objects.create(company=self.other_company, membership=self.foreign_membership, employee_number="FOREIGN", first_name="Foreign", joining_date=date(2026, 1, 1))
        foreign_request = LeaveRequest.objects.create(company=self.other_company, employee=foreign_employee, leave_type=LeaveType.objects.create(company=self.other_company, name="Other", annual_allocation="5.00"), start_date=leave_day(7), end_date=leave_day(7), duration="1.00", reason="Other")
        response = self.client.get(f"/api/plugins/hrms/leave/requests/{foreign_request.id}/")
        self.assertEqual(response.status_code, 404)
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        blocked = self.client.get("/api/plugins/hrms/leave/types/")
        self.assertEqual(blocked.status_code, 403)

    def test_leave_type_allocation_syncs_to_untouched_balance(self):
        self.client.get("/api/plugins/hrms/leave/balances/me/")
        self.leave_type.annual_allocation = "12.00"
        self.leave_type.save(update_fields=["annual_allocation", "updated_at"])

        response = self.client.get("/api/plugins/hrms/leave/balances/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["allocated_days"], "12.00")

    def test_balance_list_creates_only_scoped_active_balances_for_company_local_year(self):
        self.company.timezone = "Asia/Kolkata"
        self.company.save(update_fields=["timezone"])
        LeavePolicy.objects.create(
            company=self.company, leave_year_start_month=4, leave_year_start_day=1,
        )
        LeaveType.objects.create(
            company=self.company, name="Inactive", annual_allocation="5.00", is_active=False,
        )
        instant = datetime(2026, 3, 31, 20, tzinfo=UTC)

        with patch("django.utils.timezone.now", return_value=instant):
            response = self.client.get("/api/plugins/hrms/leave/balances/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["leave_year"], 2026)
        self.assertEqual(response.data[0]["available_days"], Decimal("10.00"))
        self.assertEqual(
            list(LeaveBalance.objects.values_list("employee_id", "leave_type_id", "leave_year")),
            [(self.employee.pk, self.leave_type.pk, 2026)],
        )
