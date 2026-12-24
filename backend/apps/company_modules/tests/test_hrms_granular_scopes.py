from datetime import date
from io import StringIO
import json

from django.test import TestCase
from django.core.management import call_command
from django.core.exceptions import ValidationError

from apps.authorization.models import Permission, RolePermission
from apps.memberships.models import MembershipRole
from pulse_plugin_hrms.models import Employee, LeaveRequest
from pulse_plugin_hrms.services.scope import read_employees
from pulse_plugin_hrms.services.employees import update_employee
from pulse_plugin_hrms.services.leave import submit_leave_request
from pulse_plugin_hrms.notifications import hr_approver_users

from .test_hrms_leave_approval_flow import API, LeaveFlowFixtures


class GranularScopeTests(LeaveFlowFixtures, TestCase):
    def grant(self, role, codename):
        permission, _ = Permission.objects.get_or_create(codename=codename,
            defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN,
                "is_active": True})
        RolePermission.objects.get_or_create(role=role, permission=permission)

    def test_own_team_all_and_legacy_union(self):
        direct = Employee.objects.create(company=self.company, employee_number="REPORT",
            first_name="Direct", joining_date=date(2025, 1, 1), reporting_manager=self.requester,
            employment_status=Employee.EmploymentStatus.INACTIVE)
        other = Employee.objects.create(company=self.company, employee_number="OTHER",
            first_name="Other", joining_date=date(2025, 1, 1))
        membership = self.requester_membership

        def ids(perms):
            return set(read_employees(company=self.company, membership=membership,
                permissions=set(perms), resource="leave").values_list("pk", flat=True))

        self.assertEqual(ids(["hrms.leave.view_own"]), {self.requester.pk})
        self.assertEqual(ids(["hrms.leave.view_team"]), {direct.pk})
        self.assertEqual(ids(["hrms.leave.view_own", "hrms.leave.view_team"]), {self.requester.pk, direct.pk})
        self.assertIn(other.pk, ids(["hrms.leave.view_all"]))
        self.assertEqual(ids(["hrms.leave.view"]), {self.requester.pk, direct.pk})
        self.assertIn(other.pk, ids(["hrms.leave.view", "hrms.employee.manage"]))
        self.assertEqual(ids(["hrms.leave.view_own", "hrms.employee.manage"]), {self.requester.pk})
        direct.reporting_manager = self.manager
        direct.save(update_fields=["reporting_manager"])
        self.assertNotIn(direct.pk, ids(["hrms.leave.view_team"]))

    def test_action_only_request_options_and_response(self):
        role = self.make_role("request-only", ["hrms.leave.request"])
        MembershipRole.objects.filter(membership=self.requester_membership).delete()
        MembershipRole.objects.create(membership=self.requester_membership, role=role)
        options = self.client.get(f"{API}leave/request-options/")
        self.assertEqual(options.status_code, 200, options.data)
        self.assertEqual(set(options.data), {"leave_types", "eligibility", "balances"})
        self.assertEqual(options.data["leave_types"][0]["name"], "Casual Leave")
        self.assertEqual(self.client.get(f"{API}leave/requests/").status_code, 403)

    def test_decision_only_approvals_are_scoped(self):
        role = self.make_role("decision-only", ["hrms.leave.decide"])
        MembershipRole.objects.filter(membership=self.manager_membership).delete()
        MembershipRole.objects.create(membership=self.manager_membership, role=role)
        request = LeaveRequest.objects.create(company=self.company, employee=self.requester,
            leave_type=self.leave_type, start_date=date(2027, 2, 1), end_date=date(2027, 2, 1),
            duration="1.00", reason="Personal", status=LeaveRequest.Status.PENDING)
        self.act_as(self.manager_user)
        response = self.client.get(f"{API}leave/approvals/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        detail = self.client.get(f"{API}leave/approvals/{request.pk}/")
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertNotIn("history", detail.data)
        self.assertEqual(self.client.get(f"{API}leave/requests/{request.pk}/").status_code, 403)

    def test_impact_command_is_read_only_and_repeatable(self):
        first, second = StringIO(), StringIO()
        before = Employee.objects.count()
        call_command("hrms_scope_impact", stdout=first)
        call_command("hrms_scope_impact", stdout=second)
        self.assertEqual(json.loads(first.getvalue()), json.loads(second.getvalue()))
        self.assertEqual(Employee.objects.count(), before)
        self.assertEqual(json.loads(first.getvalue())["unexpected_loss"], 0)

    def test_direct_service_calls_require_action_grants(self):
        with self.assertRaises(ValidationError):
            update_employee(employee=self.requester, validated_data={"first_name": "Changed"},
                actor=self.plain_user)
        self.requester.refresh_from_db()
        self.assertEqual(self.requester.first_name, "Riya")
        with self.assertRaises(ValidationError):
            submit_leave_request(company=self.company, employee=self.requester,
                leave_type=self.leave_type, start_date=date(2027, 2, 1), end_date=date(2027, 2, 1),
                is_half_day=False, half_day_period="", reason="Test", actor=self.plain_user)
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_approver_notifications_follow_decision_targets(self):
        self.grant(self.employee_role, "hrms.leave.decide")
        request = LeaveRequest.objects.create(company=self.company, employee=self.requester,
            leave_type=self.leave_type, start_date=date(2027, 2, 1), end_date=date(2027, 2, 1),
            duration="1.00", reason="Personal", status=LeaveRequest.Status.PENDING)
        users = hr_approver_users(company=self.company, request=request)
        self.assertIn(self.manager_user, users)
        self.assertIn(self.hr_user, users)
        self.assertNotIn(self.plain_user, users)
        self.requester.reporting_manager = None
        self.requester.save(update_fields=["reporting_manager"])
        self.assertNotIn(self.manager_user, hr_approver_users(company=self.company, request=request))
