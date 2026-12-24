"""Phase 3B acceptance: dry-run exactness and API scope/privacy on synthetic tenants."""

from datetime import UTC, date, datetime
from io import StringIO
import itertools
import json
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from pulse_plugin_hrms.models import (
    AttendanceRecord, Employee, LeaveBalance, LeavePolicy, LeaveRequest, LeaveType,
)
from pulse_plugin_hrms.services import scope as scope_module

from django.core import mail

from .test_hrms_leave_approval_flow import API, MONDAY, FRIDAY, LeaveFlowFixtures

_counter = itertools.count(1)
ALLOWED_OUTPUT_KEYS = {
    "companies_scanned", "memberships_scanned", "legacy_holders", "new_scoped_holders",
    "cross_role_widening", "manage_dependent_widening", "missing_mapping", "inactive_mapping",
    "direct_reports", "module_unavailable", "unauthorized_expansion", "unexpected_loss",
    "unresolved", "proposed_record_expansion", "proposed_record_loss", "owner_bypass",
}
SNAPSHOT_MODELS = (Company, CompanyMembership, MembershipRole, CompanyRole, RolePermission,
    Permission, CompanyModule, Employee, AttendanceRecord, LeaveType, LeavePolicy,
    LeaveRequest, LeaveBalance)


def snapshot():
    return {model.__name__: list(model.objects.order_by("pk").values()) for model in SNAPSHOT_MODELS}


def run_impact():
    out = StringIO()
    call_command("hrms_scope_impact", stdout=out)
    return json.loads(out.getvalue())


class SyntheticTenantMixin(LeaveFlowFixtures):
    """Adds role helpers and a second tenant on top of the shared leave fixtures."""

    def assign(self, membership, codenames):
        MembershipRole.objects.filter(membership=membership).delete()
        role = CompanyRole.objects.create(company=self.company, name=f"Role {next(_counter)}",
            slug=f"role-{next(_counter)}")
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN,
                    "is_active": True})
            RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=membership, role=role)
        return role

    def add_membership(self, user_email, codenames, company=None, with_employee=True,
                       employment=Employee.EmploymentStatus.ACTIVE, reports_to=None):
        company = company or self.company
        user = self.make_user(user_email, "Synthetic", user_email.split("@")[0])
        membership = CompanyMembership.objects.create(user=user, company=company,
            status=CompanyMembership.Status.ACTIVE)
        employee = None
        if with_employee:
            employee = Employee.objects.create(company=company, membership=membership,
                employee_number=f"SYN-{next(_counter)}", first_name=user.first_name,
                joining_date=date(2025, 1, 1), employment_status=employment, reporting_manager=reports_to)
        role = CompanyRole.objects.create(company=company, name=f"Syn {next(_counter)}", slug=f"syn-{next(_counter)}")
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN,
                    "is_active": True})
            RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=membership, role=role)
        return user, membership, employee

    def use(self, user):
        self.client.force_authenticate(user=user, token={"company_id": self.company.id})

    def rows(self, response):
        data = response.data
        return data["results"] if isinstance(data, dict) and "results" in data else data


class DryRunExactnessTests(SyntheticTenantMixin, TestCase):
    def setUp(self):
        super().setUp()
        # Company A: requester (EMP-1) reports to manager; plain has no reports.
        self.assign(self.requester_membership, ["hrms.leave.view"])
        self.assign(self.manager_membership, ["hrms.leave.view", "hrms.employee.view_all"])
        self.assign(self.plain_membership, ["hrms.employee.view"])
        self.legacy_leave_user, self.legacy_leave_mem, _ = self.add_membership(
            "legacy-leave@example.com", ["hrms.leave.view"], reports_to=self.manager)
        # Cross-role: legacy leave view in one role, manage-dependent widening in another.
        cross = self.add_membership("cross@example.com", ["hrms.leave.view"], reports_to=self.manager)[1]
        role = CompanyRole.objects.create(company=self.company, name="Manage only", slug="manage-only")
        permission, _ = Permission.objects.get_or_create(codename="hrms.employee.manage",
            defaults={"name": "m", "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True})
        RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=cross, role=role)
        # Missing and inactive mappings.
        self.add_membership("no-map@example.com", ["hrms.leave.view"], with_employee=False)
        self.add_membership("inactive@example.com", ["hrms.attendance.view"],
            employment=Employee.EmploymentStatus.INACTIVE)
        # New scoped holders: own+team union, and a view_all holder without a mapping.
        self.add_membership("own-team@example.com", ["hrms.leave.view_own", "hrms.leave.view_team"],
            reports_to=self.manager)
        self.add_membership("all@example.com", ["hrms.leave.view_all"], with_employee=False)
        # Legacy plus a new own grant: the new grant must not remove legacy access.
        self.add_membership("legacy-plus-own@example.com", ["hrms.employee.view", "hrms.employee.view_own"])
        # A second tenant with the same shape must be scanned but never mixed into company A.
        other_user = self.make_user("other-tenant@example.com", "Other", "Tenant")
        other_mem = self.make_membership(other_user, self.other_company)
        other_role = CompanyRole.objects.create(company=self.other_company, name="Other", slug="other")
        RolePermission.objects.create(role=other_role, permission=Permission.objects.get_or_create(
            codename="hrms.leave.view", defaults={"name": "v", "module_key": "hrms",
                "source": Permission.Source.PLUGIN, "is_active": True})[0])
        MembershipRole.objects.create(membership=other_mem, role=other_role)
        Employee.objects.create(company=self.other_company, membership=other_mem, employee_number="OTH-1",
            first_name="Other", joining_date=date(2025, 1, 1))
        Employee.objects.create(company=self.other_company, employee_number="OTH-2",
            first_name="Unlinked", joining_date=date(2025, 1, 1))
        for employee in Employee.objects.filter(company=self.company):
            for day in (MONDAY, FRIDAY):
                LeaveRequest.objects.create(company=self.company, employee=employee,
                    leave_type=self.leave_type, start_date=day, end_date=day, duration="1.00",
                    reason="Private", status=LeaveRequest.Status.PENDING)
            AttendanceRecord.objects.create(company=self.company, employee=employee,
                attendance_date=MONDAY, check_in_at=datetime(2026, 1, 5, 3, tzinfo=UTC))

    def test_command_is_read_only_repeatable_and_exact(self):
        before = snapshot()
        first = run_impact()
        second = run_impact()
        after = snapshot()
        self.assertEqual(before, after, "dry-run must not mutate any business or authorization row")
        self.assertEqual(first, second, "repeated execution must be identical")
        self.assertLessEqual(set(first), ALLOWED_OUTPUT_KEYS)
        self.assertTrue(all(isinstance(value, int) for value in first.values()))
        self.assertEqual(first, {
            "companies_scanned": 2, "memberships_scanned": 12, "legacy_holders": 10,
            "new_scoped_holders": 4, "cross_role_widening": 1, "manage_dependent_widening": 2,
            "missing_mapping": 3, "inactive_mapping": 1, "direct_reports": 4, "module_unavailable": 1,
            "owner_bypass": 0, "unauthorized_expansion": 0, "unexpected_loss": 0,
            "unresolved": 0, "proposed_record_expansion": 26, "proposed_record_loss": 0,
        })
        self.assertEqual(first["companies_scanned"], 2)
        self.assertEqual(first["unexpected_loss"], 0)
        self.assertEqual(first["proposed_record_loss"], 0)
        self.assertEqual(first["unauthorized_expansion"], 0)
        self.assertEqual(first["unresolved"], 0)
        self.assertGreaterEqual(first["cross_role_widening"], 1)
        self.assertGreaterEqual(first["manage_dependent_widening"], 1)
        self.assertGreaterEqual(first["missing_mapping"], 1)
        self.assertGreaterEqual(first["inactive_mapping"], 1)
        self.assertGreaterEqual(first["direct_reports"], 1)
        self.assertGreaterEqual(first["proposed_record_expansion"], 1)

    def test_detects_injected_loss_of_legacy_access(self):
        real = scope_module.read_employees

        def drop_one_legacy_employee(*, permissions, resource, **kwargs):
            qs = real(permissions=permissions, resource=resource, **kwargs)
            new = {f"hrms.{resource}.view_{s}" for s in ("own", "team", "all")}
            if new & set(permissions) and f"hrms.{resource}.view" in permissions:
                victim = qs.order_by("pk").first()
                if victim is not None:
                    qs = qs.exclude(pk=victim.pk)
            return qs

        with mock.patch("apps.authorization.management.commands.hrms_scope_impact.read_employees",
                side_effect=drop_one_legacy_employee):
            result = run_impact()
        self.assertGreater(result["unexpected_loss"], 0)

    def test_detects_injected_adapter_expansion(self):
        real = scope_module.read_employees

        def leak_into_adapter(*, permissions, resource, **kwargs):
            qs = real(permissions=permissions, resource=resource, **kwargs)
            new = {f"hrms.{resource}.view_{s}" for s in ("own", "team", "all")}
            if not (new & set(permissions)) and f"hrms.{resource}.view" in permissions:
                qs = Employee.objects.filter(company=kwargs["company"])
            return qs

        with mock.patch("apps.authorization.management.commands.hrms_scope_impact.read_employees",
                side_effect=leak_into_adapter):
            result = run_impact()
        self.assertGreater(result["unauthorized_expansion"], 0)


class ScopedApiAcceptanceTests(SyntheticTenantMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.inactive_report = Employee.objects.create(company=self.company, reporting_manager=self.manager,
            employee_number="INACT", first_name="Gone", joining_date=date(2024, 1, 1),
            employment_status=Employee.EmploymentStatus.INACTIVE)
        self.attendance_of_inactive = AttendanceRecord.objects.create(company=self.company,
            employee=self.inactive_report, attendance_date=date(2026, 1, 1),
            check_in_at=datetime(2026, 1, 1, 3, tzinfo=UTC))

    def test_own_scope_is_strictly_self(self):
        self.assign(self.requester_membership, ["hrms.employee.view_own", "hrms.attendance.view_own"])
        self.use(self.requester_user)
        ids = {row["id"] for row in self.rows(self.client.get(f"{API}employees/"))}
        self.assertEqual(ids, {self.requester.pk})
        self.assertEqual(self.client.get(f"{API}employees/{self.plain.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}employees/?self=true").status_code, 200)
        self.assertEqual(self.client.get(f"{API}attendance/me/").status_code, 200)

    def test_team_scope_includes_inactive_reports_and_excludes_self_and_others(self):
        self.assign(self.manager_membership, ["hrms.employee.view_team", "hrms.attendance.view_team"])
        self.use(self.manager_user)
        ids = {row["id"] for row in self.rows(self.client.get(f"{API}employees/"))}
        self.assertEqual(ids, {self.requester.pk, self.inactive_report.pk})
        self.assertEqual(self.client.get(f"{API}employees/{self.plain.pk}/").status_code, 404)
        attendance = self.rows(self.client.get(f"{API}attendance/"))
        employees = {row["employee"] for row in attendance}
        self.assertIn(self.inactive_report.pk, employees)
        self.assertNotIn(self.manager.pk, employees)
        self.assertEqual(self.client.get(f"{API}attendance/me/").status_code, 403)

    def test_team_scope_follows_reporting_manager_reassignment(self):
        self.assign(self.manager_membership, ["hrms.employee.view_team"])
        self.use(self.manager_user)
        self.requester.reporting_manager = None
        self.requester.save(update_fields=["reporting_manager"])
        ids = {row["id"] for row in self.rows(self.client.get(f"{API}employees/"))}
        self.assertNotIn(self.requester.pk, ids)

    def test_all_scope_includes_inactive_without_mapping_and_stays_tenant_bound(self):
        self.assign(self.hr_membership, ["hrms.employee.view_all", "hrms.attendance.view_all"])
        self.use(self.hr_user)
        ids = {row["id"] for row in self.rows(self.client.get(f"{API}employees/"))}
        self.assertEqual(ids, set(Employee.objects.filter(company=self.company).values_list("pk", flat=True)))
        other = Employee.objects.create(company=self.other_company, employee_number="X", first_name="X",
            joining_date=date(2025, 1, 1))
        self.assertEqual(self.client.get(f"{API}employees/{other.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}employees/{self.plain.pk}/").status_code, 200)

    def test_all_scope_does_not_grant_writes(self):
        self.assign(self.hr_membership, ["hrms.employee.view_all"])
        self.use(self.hr_user)
        response = self.client.patch(f"{API}employees/{self.plain.pk}/", {"first_name": "Nope"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_action_only_employee_create_returns_minimal_acknowledgment(self):
        self.assign(self.hr_membership, ["hrms.employee.manage"])
        self.use(self.hr_user)
        response = self.client.post(f"{API}employees/", {"employee_number": "NEW-1", "first_name": "New",
            "joining_date": "2026-01-01"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data), {"id", "created"})

    def test_action_only_check_in_returns_minimal_projection(self):
        self.assign(self.requester_membership, ["hrms.attendance.check_in"])
        self.use(self.requester_user)
        response = self.client.post(f"{API}attendance/check-in/", {}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertLessEqual(set(response.data), {"id", "status", "check_in_at"})
        self.assertEqual(self.client.get(f"{API}attendance/").status_code, 403)

    def test_action_only_leave_request_has_no_history_or_balances(self):
        self.assign(self.requester_membership, ["hrms.leave.request"])
        self.use(self.requester_user)
        options = self.client.get(f"{API}leave/request-options/")
        self.assertEqual(options.status_code, 200, options.data)
        self.assertNotIn("pending_days", str(options.data))
        response = self.client.post(f"{API}leave/requests/", {"leave_type_id": self.leave_type.pk,
            "start_date": "2027-03-01", "end_date": "2027-03-01", "is_half_day": False, "half_day_period": "",
            "reason": "Trip"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertLessEqual(set(response.data), {"id", "status"})
        self.assertEqual(self.client.get(f"{API}leave/requests/").status_code, 403)

    def test_request_options_require_active_linked_employee(self):
        self.assign(self.hr_membership, ["hrms.leave.request"])
        self.use(self.hr_user)
        self.assertEqual(self.client.get(f"{API}leave/request-options/").status_code, 404)

    def test_cross_company_ids_are_hidden(self):
        self.assign(self.requester_membership, ["hrms.employee.view_all", "hrms.leave.view_all"])
        self.use(self.requester_user)
        foreign = Employee.objects.create(company=self.other_company, employee_number="F", first_name="F",
            joining_date=date(2025, 1, 1))
        self.assertEqual(self.client.get(f"{API}employees/{foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}leave/requests/?employee_id={foreign.pk}").status_code, 200)

    def test_dashboard_team_counts_use_team_population(self):
        self.assign(self.manager_membership, ["hrms.employee.view_team", "hrms.leave.view_team"])
        self.use(self.manager_user)
        LeaveRequest.objects.create(company=self.company, employee=self.requester, leave_type=self.leave_type,
            start_date=MONDAY, end_date=MONDAY, duration="1.00", reason="Private", status=LeaveRequest.Status.PENDING)
        LeaveRequest.objects.create(company=self.company, employee=self.plain, leave_type=self.leave_type,
            start_date=MONDAY, end_date=MONDAY, duration="1.00", reason="Private", status=LeaveRequest.Status.PENDING)
        response = self.client.get(f"{API}dashboard/")
        self.assertEqual(response.status_code, 200)
        team = response.data["widgets"].get("team", {})
        self.assertEqual(team.get("total_active_employees"), 1)
        self.assertEqual(team.get("pending_leave_requests"), 1)

    def test_suspended_membership_module_and_revocation_deny_everything(self):
        self.assign(self.requester_membership, ["hrms.employee.view_own"])
        self.use(self.requester_user)
        self.assertEqual(self.client.get(f"{API}employees/").status_code, 200)
        CompanyMembership.objects.filter(pk=self.requester_membership.pk).update(
            status=CompanyMembership.Status.SUSPENDED)
        self.assertNotEqual(self.client.get(f"{API}employees/").status_code, 200)
        CompanyMembership.objects.filter(pk=self.requester_membership.pk).update(
            status=CompanyMembership.Status.ACTIVE)
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=False)
        self.assertNotEqual(self.client.get(f"{API}employees/").status_code, 200)
        CompanyModule.objects.filter(company=self.company, module_key="hrms").update(is_enabled=True)
        RolePermission.objects.filter(permission__codename="hrms.employee.view_own").delete()
        self.assertNotEqual(self.client.get(f"{API}employees/").status_code, 200)

    def test_personal_endpoints_never_open_for_team_or_all_alone(self):
        self.assign(self.requester_membership, ["hrms.employee.view_all", "hrms.leave.view_all",
            "hrms.attendance.view_all", "hrms.attendance.view_team"])
        self.use(self.requester_user)
        self.assertEqual(self.client.get(f"{API}employees/me/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}attendance/me/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}leave/balances/me/").status_code, 403)


class ActionResponsePrivacyAndDelayedNotificationTests(SyntheticTenantMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.pending = LeaveRequest.objects.create(company=self.company, employee=self.requester,
            leave_type=self.leave_type, start_date=MONDAY, end_date=MONDAY, duration="1.00",
            reason="Private reason", status=LeaveRequest.Status.PENDING, reporting_manager=self.manager)
        self.record = AttendanceRecord.objects.create(company=self.company, employee=self.requester,
            attendance_date=MONDAY, check_in_at=datetime(2026, 1, 5, 3, tzinfo=UTC))

    def test_decision_only_approval_response_is_minimal(self):
        self.assign(self.manager_membership, ["hrms.leave.decide"])
        self.use(self.manager_user)
        response = self.client.post(f"{API}leave/requests/{self.pending.pk}/approve/", {"comment": ""}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertLessEqual(set(response.data), {"id", "status"})
        self.assertNotIn("reason", str(response.data))

    def test_correction_response_is_minimal_for_manage_only_actor(self):
        self.assign(self.hr_membership, ["hrms.attendance.manage"])
        self.use(self.hr_user)
        response = self.client.patch(f"{API}attendance/{self.record.pk}/correct/", {
            "check_in_at": "2026-01-05T03:00:00Z", "check_out_at": "2026-01-05T11:00:00Z",
            "reason": "Forgot to punch out"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn("employee", response.data)
        self.assertNotIn("reason", response.data)

    def test_delayed_hr_email_rechecks_eligibility_at_send_time(self):
        from pulse_plugin_hrms.tasks import send_leave_email

        self.assign(self.hr_membership, ["hrms.leave.decide", "hrms.employee.manage"])
        mail.outbox = []
        send_leave_email.run(self.pending.pk, "submitted", "hr", self.hr_user.pk)
        self.assertEqual(len(mail.outbox), 1)
        # An eligible decision maker needs the reason to decide; it is not a leak for them.
        self.assertIn("Private reason", mail.outbox[0].body)

        RolePermission.objects.filter(permission__codename="hrms.leave.decide").delete()
        mail.outbox = []
        send_leave_email.run(self.pending.pk, "submitted", "hr", self.hr_user.pk)
        self.assertEqual(mail.outbox, [])

    def test_manager_fyi_email_omits_leave_reason(self):
        from pulse_plugin_hrms.tasks import send_leave_email

        mail.outbox = []
        send_leave_email.run(self.pending.pk, "submitted", "manager", self.manager_user.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("Private reason", mail.outbox[0].body)

    def test_owner_bypass_keeps_full_hrms_read_access(self):
        from apps.authorization.catalog import HRMS_PERMISSION_DEFINITIONS

        # Production seeds the HRMS catalog through plugin registration; tests must do the same.
        for codename, label, description, active in HRMS_PERMISSION_DEFINITIONS:
            Permission.objects.get_or_create(codename=codename, defaults={
                "name": label, "description": description, "module_key": "hrms",
                "source": Permission.Source.PLUGIN, "is_active": active})
        self.hr_membership.role = CompanyMembership.Role.OWNER
        self.hr_membership.save(update_fields=["role"])
        MembershipRole.objects.filter(membership=self.hr_membership).delete()
        self.use(self.hr_user)
        self.assertEqual(self.client.get(f"{API}employees/").status_code, 200)
        self.assertEqual(self.client.get(f"{API}leave/approvals/").status_code, 200)
