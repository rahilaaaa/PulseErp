"""Assistant answers for HRMS: same scope as the screens, no private text and no writes."""
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.assistant.tests.support import AssistantMixin
from apps.memberships.models import MembershipRole
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday, Employee, LeaveBalance, LeavePolicy, LeaveRequest

from .test_hrms_leave_approval_flow import API, LeaveFlowFixtures


class HrmsAssistantTests(AssistantMixin, LeaveFlowFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.switch_on(self.company)
        self.today = timezone.localtime(timezone.now(), ZoneInfo(self.company.timezone)).date()

    def allow(self, membership, *codenames):
        """Replace the member's roles with exactly these permissions."""
        MembershipRole.objects.filter(membership=membership).delete()
        role = self.make_role(f"only-{membership.pk}-{len(codenames)}-{abs(hash(codenames))}", list(codenames))
        MembershipRole.objects.create(membership=membership, role=role)

    def leave(self, employee, status="pending", days=3, start=None):
        start = start or self.today
        return LeaveRequest.objects.create(company=self.company, employee=employee, leave_type=self.leave_type, start_date=start,
                                           end_date=start + timedelta(days=days - 1), duration=days, reason="PRIVATE medical reason",
                                           decision_comment="PRIVATE comment", status=status)

    def attend(self, employee, hour=9, out=17, day=None):
        zone = ZoneInfo(self.company.timezone)
        day = day or self.today
        at = lambda value: datetime(day.year, day.month, day.day, value, tzinfo=zone)
        return AttendanceRecord.objects.create(company=self.company, employee=employee, check_in_at=at(hour), check_out_at=at(out) if out else None,
                                               attendance_date=day, status="present" if out else "incomplete")

    def test_leave_balance_matches_my_leave(self):
        self.leave(self.requester, "approved", 2)
        self.leave(self.requester, "pending", 1)
        row = self.rows(self.run_tool(self.requester_membership, "hrms.my_leave_balance"))[0]
        screen = self.client_for(self.requester_membership).get(f"{API}leave/balances/me/").data
        screen = (screen["results"] if isinstance(screen, dict) else screen)[0]
        self.assertEqual(row["badge"], f"{Decimal(screen['available_days'])} days available")
        self.assertEqual(row["detail"], "10.00 allocated · 2.00 used · 1.00 pending")

    def test_unused_balance_follows_current_allocation(self):
        client = self.client_for(self.requester_membership)
        client.get(f"{API}leave/balances/me/")
        self.assertEqual(LeaveBalance.objects.get(employee=self.requester).allocated_days, Decimal("10.00"))
        self.leave_type.annual_allocation = Decimal("15.00")
        self.leave_type.save()
        before = self.rows(self.run_tool(self.requester_membership, "hrms.my_leave_balance"))[0]["badge"]
        dashboard = client.get(f"{API}dashboard/").data["widgets"]["leave"]["balances"][0]["available_days"]
        client.get(f"{API}leave/balances/me/")
        after = LeaveBalance.objects.get(employee=self.requester).allocated_days
        self.assertEqual((before, dashboard, after), ("15.00 days available", "15.00", Decimal("15.00")))

    def test_used_balance_keeps_its_allocation(self):
        LeaveBalance.objects.create(company=self.company, employee=self.requester, leave_type=self.leave_type, leave_year=self.today.year,
                                    allocated_days=10, used_days=2)
        self.leave_type.annual_allocation = Decimal("15.00")
        self.leave_type.save()
        self.leave(self.requester, "approved", 2)
        self.assertIn("8.00 days", self.rows(self.run_tool(self.requester_membership, "hrms.my_leave_balance"))[0]["badge"])

    def test_leave_requests_are_personal_and_without_reasons(self):
        self.leave(self.requester)
        self.leave(self.requester, "approved", start=self.today + timedelta(days=60))
        self.leave(self.plain)
        turn = self.run_tool(self.requester_membership, "hrms.my_leave_requests")
        self.assertEqual(self.total(turn), 2)
        self.assertNotIn("PRIVATE", str(turn))
        self.assertEqual(self.total(self.run_tool(self.requester_membership, "hrms.my_leave_requests", status="approved")), 1)
        self.assertEqual(self.total(self.run_tool(self.requester_membership, "hrms.my_leave_requests", period="today")), 1)

    def test_broad_grants_do_not_open_personal_tools(self):
        self.allow(self.requester_membership, "hrms.leave.view_all", "hrms.attendance.view_all")
        for tool in ("hrms.my_leave_balance", "hrms.my_leave_requests", "hrms.my_attendance"):
            self.assertEqual(self.run_tool(self.requester_membership, tool)["cards"], [], tool)

    def test_action_only_user_gets_no_history(self):
        self.allow(self.requester_membership, "hrms.attendance.check_in", "hrms.leave.request")
        self.attend(self.requester)
        self.assertEqual(self.start(self.requester_membership)[1]["suggestions"], [])
        self.assertEqual(self.run_tool(self.requester_membership, "hrms.my_attendance")["cards"], [])

    def test_my_attendance(self):
        self.allow(self.requester_membership, "hrms.attendance.view_own")
        self.attend(self.requester, 9, 17)
        self.attend(self.requester, 18, None)
        self.attend(self.plain)
        turn = self.run_tool(self.requester_membership, "hrms.my_attendance", period="today")
        self.assertEqual([row["detail"] for row in self.rows(turn)], ["Checked in at 18:00, not checked out", "09:00 – 17:00 · 8 h 0 min"])
        self.assertIn("checked in since 18:00", str(turn["cards"]))

    def test_team_attendance_is_direct_reports_only(self):
        self.allow(self.manager_membership, "hrms.attendance.view_team")
        self.plain.reporting_manager = self.requester  # a report of a report
        self.plain.save()
        for employee in (self.requester, self.plain, self.manager):
            self.attend(employee)
        turn = self.run_tool(self.manager_membership, "hrms.team_attendance", period="today")
        self.assertEqual([row["title"] for row in self.rows(turn)], ["Riya Requester"])
        self.assertEqual(turn["scope"], "Your direct reports")
        self.assertIn("does not mean someone was absent", str(turn["cards"]))
        self.allow(self.manager_membership, "hrms.attendance.view_all")
        everyone = self.run_tool(self.manager_membership, "hrms.team_attendance")
        self.assertEqual((self.total(everyone), everyone["scope"]), (2, "All other employees"))

    def test_reporting_line_change_applies_at_once(self):
        self.allow(self.manager_membership, "hrms.attendance.view_team")
        self.attend(self.requester)
        client, caps = self.start(self.manager_membership)
        first = self.say(client, caps["context"], "Show my team's attendance today").data
        self.assertEqual(self.total(first), 1)
        self.requester.reporting_manager = None
        self.requester.save()
        self.assertEqual(self.total(self.say(client, first["context"], "and today").data), 0)

    def test_leave_approvals_exclude_own_and_match_screen(self):
        own = Employee.objects.create(company=self.company, membership=self.hr_membership, employee_number="HR-1", first_name="Hari",
                                      last_name="HR", joining_date=self.today)
        for employee in (own, self.requester, self.plain):
            self.leave(employee)
        turn = self.run_tool(self.hr_membership, "hrms.leave_approvals")
        screen = self.client_for(self.hr_membership).get(f"{API}leave/approvals/?status=pending").data
        self.assertEqual(self.total(turn), len(screen["results"] if isinstance(screen, dict) else screen))
        self.assertEqual(self.total(turn), 2)
        self.assertNotIn("PRIVATE", str(turn))
        self.assertNotIn("Hari", str(turn))
        self.assertEqual(self.run_tool(self.requester_membership, "hrms.leave_approvals")["cards"], [])

    def test_employee_info(self):
        self.allow(self.manager_membership, "hrms.employee.view_own", "hrms.employee.view_team")
        turn = self.run_tool(self.manager_membership, "hrms.employee_info", name="riya")
        self.assertEqual(turn["message"], "Riya Requester.")
        self.assertNotIn("@", str(turn["cards"]))
        self.assertNotIn("2025", str(turn["cards"]))
        hidden = self.run_tool(self.manager_membership, "hrms.employee_info", name="Pat Plain")
        self.assertEqual(hidden["message"], self.run_tool(self.manager_membership, "hrms.employee_info", name="Nobody")["message"])
        self.assertEqual(self.run_tool(self.manager_membership, "hrms.employee_info")["message"], "Mona Manager.")
        self.allow(self.manager_membership, "hrms.employee.view_all")
        self.assertEqual(len(self.run_tool(self.manager_membership, "hrms.employee_info", name="r")["choices"]), 2)

    def test_holidays(self):
        self.allow(self.requester_membership, "hrms.holiday.view")
        for offset, name in ((-5, "Past"), (3, "Soon"), (90, "Later")):
            CompanyHoliday.objects.create(company=self.company, date=self.today + timedelta(days=offset), name=name)
        CompanyHoliday.objects.create(company=self.other_company, date=self.today + timedelta(days=2), name="Foreign")
        self.assertEqual([row["title"] for row in self.rows(self.run_tool(self.requester_membership, "hrms.holidays"))], ["Soon", "Later"])

    def test_module_switched_off(self):
        from apps.company_modules.models import CompanyModule
        CompanyModule.objects.update(is_enabled=False)
        self.assertEqual(self.start(self.hr_membership)[1]["suggestions"], [])
        self.assertEqual(self.run_tool(self.hr_membership, "hrms.leave_approvals")["cards"], [])

    def test_balance_on_a_29_february_leave_year(self):
        LeavePolicy.objects.create(company=self.company, leave_year_start_month=2, leave_year_start_day=29)
        self.assertIn("days available", str(self.run_tool(self.requester_membership, "hrms.my_leave_balance")["cards"]))

    def test_no_writes(self):
        self.allow(self.hr_membership, "hrms.leave.view", "hrms.leave.decide", "hrms.employee.manage", "hrms.employee.view_own",
                   "hrms.attendance.view", "hrms.attendance.manage", "hrms.holiday.view")
        Employee.objects.create(company=self.company, membership=self.hr_membership, employee_number="HR-1", first_name="Hari", joining_date=self.today)
        for tool in ("my_leave_balance", "my_leave_requests", "my_attendance", "holidays", "team_attendance", "leave_approvals", "employee_info"):
            with CaptureQueriesContext(connection) as queries:
                turn = self.run_tool(self.hr_membership, f"hrms.{tool}")
            self.assertTrue(turn["cards"], tool)
            writes = [row["sql"] for row in queries if row["sql"].split()[0] in ("INSERT", "UPDATE", "DELETE") and "assistant_" not in row["sql"]]
            self.assertEqual(writes, [], tool)
        self.assertFalse(LeavePolicy.objects.exists() or LeaveBalance.objects.exists())
