from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from django.db import close_old_connections
from django.core.exceptions import ValidationError
from django.test import TransactionTestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.plugin_manager.models import ModuleCatalog
from apps.memberships.models import CompanyMembership, MembershipRole
from pulse_plugin_hrms.models import Employee, LeaveRequest, LeaveRequestHistory, LeaveType
from pulse_plugin_hrms.services.leave import decide_leave_request, submit_leave_request



def _next_monday_on_or_after(days_ahead):
    target = date.today() + timedelta(days=days_ahead)
    return target + timedelta(days=(7 - target.weekday()) % 7)


# The original fixtures used December 2026 (starting Monday 7 Dec).
# Dates are shifted to a future Monday so tests keep their weekday
# pattern and do not expire. leave_day(7) is the base Monday.
BASE_MONDAY = _next_monday_on_or_after(60)


def leave_day(december_day):
    return BASE_MONDAY + timedelta(days=int(december_day) - 7)


class HRMSLeaveConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def setUp(self):
        self.company = Company.objects.create(name="Concurrency Co", industry="Technology", business_email="concurrency@company.example", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE)
        ModuleCatalog.objects.create(key="hrms", name="HRMS", version="1.0", status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True, requires_subscription=False)
        CompanyModule.objects.create(company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED,
            is_enabled=True)
        self.user = User.objects.create_user(email="concurrency@example.com", password="TestPassword123!")
        self.approver = User.objects.create_user(email="approver-concurrency@example.com", password="TestPassword123!")
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        CompanyMembership.objects.create(user=self.approver, company=self.company, status=CompanyMembership.Status.ACTIVE)
        self.grant_approver_permissions()
        requester_role = CompanyRole.objects.create(company=self.company, name="Requester", slug="requester")
        MembershipRole.objects.create(membership=self.membership, role=requester_role)
        request_permission, _ = Permission.objects.get_or_create(codename="hrms.leave.request",
            defaults={"name": "Request leave", "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.create(role=requester_role, permission=request_permission)
        self.manager_employee = Employee.objects.create(company=self.company, membership=CompanyMembership.objects.get(user=self.approver, company=self.company), employee_number="MGR-001", first_name="Manager", joining_date=date(2025, 1, 1))
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-C", first_name="Concurrent", joining_date=date(2026, 1, 1), reporting_manager=self.manager_employee)
        self.leave_type = LeaveType.objects.create(company=self.company, name="Annual", annual_allocation="10.00")

    def grant_approver_permissions(self):
        approver_membership = CompanyMembership.objects.get(user=self.approver, company=self.company)
        role = CompanyRole.objects.create(company=self.company, name="Approver", slug="approver")
        MembershipRole.objects.create(membership=approver_membership, role=role)
        for codename in ("hrms.leave.view", "hrms.leave.decide"):
            permission, _ = Permission.objects.get_or_create(
                codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True},
            )
            RolePermission.objects.create(role=role, permission=permission)

    def _decide(self, request_id):
        close_old_connections()
        try:
            return decide_leave_request(request_id=request_id, company=self.company, actor=self.approver, approve=True)
        except (ValidationError, LeaveRequest.DoesNotExist):
            return None
        finally:
            close_old_connections()

    def _submit(self, start_date):
        close_old_connections()
        try:
            return submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=start_date, end_date=start_date, is_half_day=False, half_day_period="", reason="Concurrent request", actor=self.user)
        except ValidationError:
            return None
        finally:
            close_old_connections()

    def _cancel(self, request_id):
        from pulse_plugin_hrms.services.leave import cancel_leave_request
        close_old_connections()
        try:
            return cancel_leave_request(request_id=request_id, company=self.company, actor=self.user)
        except (ValidationError, LeaveRequest.DoesNotExist):
            return None
        finally:
            close_old_connections()

    def test_concurrent_approval_of_same_request_has_one_effect(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=leave_day(7), end_date=leave_day(7), is_half_day=False, half_day_period="", reason="One day", actor=self.user)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._decide, [request.id, request.id]))
        request.refresh_from_db()
        self.assertEqual(request.status, LeaveRequest.Status.APPROVED)
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(LeaveRequestHistory.objects.filter(leave_request=request).count(), 2)

    def test_concurrent_requests_reserve_remaining_balance_once(self):
        self.leave_type.annual_allocation = "1.00"
        self.leave_type.save(update_fields=["annual_allocation", "updated_at"])
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._submit, [leave_day(7), leave_day(8)]))
        self.assertEqual(sum(result is not None for result in results), 1)
        request = LeaveRequest.objects.get(employee=self.employee)
        self.assertEqual(request.duration, 1)
        from pulse_plugin_hrms.models import LeaveBalance
        self.assertEqual(LeaveBalance.objects.get(employee=self.employee, leave_type=self.leave_type).pending_days, 1)

    def test_approval_and_cancellation_race_has_one_terminal_transition(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=leave_day(9), end_date=leave_day(9), is_half_day=False, half_day_period="", reason="Race", actor=self.user)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda action: action(request.id), [self._decide, self._cancel]))
        request.refresh_from_db()
        self.assertIn(request.status, {LeaveRequest.Status.APPROVED, LeaveRequest.Status.CANCELLED})
        self.assertEqual(sum(result is not None for result in results), 1)

    def test_repeated_cancellation_has_one_effect(self):
        request = submit_leave_request(company=self.company, employee=self.employee, leave_type=self.leave_type, start_date=leave_day(10), end_date=leave_day(10), is_half_day=False, half_day_period="", reason="Cancel", actor=self.user)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(self._cancel, [request.id, request.id]))
        request.refresh_from_db()
        self.assertEqual(request.status, LeaveRequest.Status.CANCELLED)
        self.assertEqual(sum(result is not None for result in results), 1)
