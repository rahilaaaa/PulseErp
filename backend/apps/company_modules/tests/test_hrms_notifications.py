"""In-app notifications for HRMS attendance, employee and holiday events."""

from datetime import date, datetime, timedelta, timezone as dt_timezone

from django.core import mail
from django.test import TestCase

from apps.authorization.models import Permission, RolePermission
from apps.notifications.models import Notification
from pulse_plugin_hrms.models import AttendanceRecord, CompanyHoliday

from .test_hrms_leave_approval_flow import API, LeaveFlowFixtures


class HrmsNotificationTests(LeaveFlowFixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.grant(self.hr_role, "hrms.attendance.manage", "hrms.holiday.manage", "hrms.holiday.view")
        self.grant(self.employee_role, "hrms.holiday.view")

    def grant(self, role, *codenames):
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(
                codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True},
            )
            RolePermission.objects.get_or_create(role=role, permission=permission)

    def test_attendance_correction_notifies_the_employee(self):
        record = AttendanceRecord.objects.create(
            company=self.company, employee=self.requester,
            check_in_at=datetime(2026, 1, 2, 9, 0, tzinfo=dt_timezone.utc),
            attendance_date=date(2026, 1, 2), status=AttendanceRecord.Status.INCOMPLETE,
        )
        self.act_as(self.hr_user)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(f"{API}attendance/{record.id}/correct/", {
                "check_in_at": "2026-01-02T08:30:00Z",
                "check_out_at": "2026-01-02T17:00:00Z",
                "reason": "Forgot to check out",
            }, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        item = Notification.objects.get(event_type="hrms.attendance.corrected")
        self.assertEqual(item.recipient, self.requester_user)
        self.assertIn("Forgot to check out", item.body)
        self.assertEqual(item.link, f"/hrms/attendance?record={record.id}")
        self.assertEqual(len(mail.outbox), 0)  # in-app only by default

    def test_new_reporting_manager_and_employee_are_told(self):
        self.act_as(self.hr_user)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.patch(
                f"{API}employees/{self.plain.id}/", {"reporting_manager_id": self.manager.id}, format="json",
            )

        self.assertEqual(response.status_code, 200, response.data)
        items = Notification.objects.filter(event_type="hrms.employee.manager_assigned")
        self.assertCountEqual([n.recipient for n in items], [self.manager_user, self.plain_user])
        self.assertEqual(items.get(recipient=self.manager_user).title, "Pat Plain now reports to you")

    def test_unchanged_manager_sends_nothing(self):
        self.act_as(self.hr_user)

        with self.captureOnCommitCallbacks(execute=True):
            self.client.patch(
                f"{API}employees/{self.requester.id}/", {"reporting_manager_id": self.manager.id}, format="json",
            )

        self.assertFalse(Notification.objects.filter(event_type="hrms.employee.manager_assigned").exists())

    def test_holiday_is_announced_in_app_only(self):
        self.act_as(self.hr_user)
        holiday_date = date.today() + timedelta(days=30)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"{API}holidays/", {"date": holiday_date.isoformat(), "name": "Founders Day"}, format="json")

        self.assertEqual(response.status_code, 201, response.data)
        items = Notification.objects.filter(event_type="hrms.holiday.announced")
        self.assertCountEqual(
            [n.recipient for n in items],
            [self.requester_user, self.manager_user, self.plain_user],  # not the HR actor
        )
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(all(n.company == self.company for n in items))

    def test_past_holiday_is_not_announced(self):
        CompanyHoliday.objects.all().delete()
        self.act_as(self.hr_user)

        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"{API}holidays/", {"date": "2020-01-01", "name": "Old"}, format="json")

        self.assertFalse(Notification.objects.exists())
