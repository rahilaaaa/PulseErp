from datetime import date, datetime, timezone as dt_timezone

from django.test import TestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from pulse_plugin_hrms.models import AttendanceRecord, Employee
from pulse_plugin_hrms.services.attendance import auto_checkout_open_sessions


class AutoCheckoutTests(TestCase):
    def setUp(self):
        self.company = self.company_factory("A", "Asia/Kolkata")
        self.user = User.objects.create_user(email="asha@example.com", password="TestPassword123!", first_name="Asha", last_name="User")
        self.membership = CompanyMembership.objects.create(user=self.user, company=self.company, status=CompanyMembership.Status.ACTIVE)
        self.employee = Employee.objects.create(company=self.company, membership=self.membership, employee_number="EMP-001", first_name="Asha", joining_date=date(2026, 1, 1))

    def company_factory(self, suffix, timezone):
        return Company.objects.create(name=f"Company {suffix}", industry="Technology", business_email=f"{suffix}@example.com", phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345", country="India", status=Company.Status.ACTIVE, timezone=timezone)

    def open_session(self, company=None, employee=None, attendance_date=date(2026, 1, 2)):
        # 09:00 company-local on the attendance date, stored in UTC.
        check_in = datetime(2026, 1, 2, 3, 30, tzinfo=dt_timezone.utc)  # 09:00 IST
        return AttendanceRecord.objects.create(
            company=company or self.company, employee=employee or self.employee,
            check_in_at=check_in, attendance_date=attendance_date,
            status=AttendanceRecord.Status.INCOMPLETE,
        )

    def test_open_session_is_closed_at_company_local_midnight(self):
        record = self.open_session()

        # 23:59 IST on 2 Jan: still before midnight.
        self.assertEqual(auto_checkout_open_sessions(datetime(2026, 1, 2, 18, 29, tzinfo=dt_timezone.utc)), 0)
        record.refresh_from_db()
        self.assertIsNone(record.check_out_at)

        # 00:01 IST on 3 Jan: closed, recorded at exactly midnight IST.
        self.assertEqual(auto_checkout_open_sessions(datetime(2026, 1, 2, 18, 31, tzinfo=dt_timezone.utc)), 1)
        record.refresh_from_db()
        self.assertEqual(record.check_out_at, datetime(2026, 1, 2, 18, 30, tzinfo=dt_timezone.utc))
        self.assertEqual(record.status, AttendanceRecord.Status.PRESENT)

    def test_closed_sessions_are_not_changed(self):
        record = self.open_session()
        record.check_out_at = datetime(2026, 1, 2, 12, 0, tzinfo=dt_timezone.utc)
        record.status = AttendanceRecord.Status.PRESENT
        record.save()

        self.assertEqual(auto_checkout_open_sessions(datetime(2026, 1, 3, 12, 0, tzinfo=dt_timezone.utc)), 0)
        record.refresh_from_db()
        self.assertEqual(record.check_out_at, datetime(2026, 1, 2, 12, 0, tzinfo=dt_timezone.utc))

    def test_bad_company_timezone_does_not_stop_other_companies(self):
        broken = self.company_factory("B", "Not/AZone")
        broken_user = User.objects.create_user(email="ravi@example.com", password="TestPassword123!", first_name="Ravi", last_name="User")
        broken_membership = CompanyMembership.objects.create(user=broken_user, company=broken, status=CompanyMembership.Status.ACTIVE)
        broken_employee = Employee.objects.create(company=broken, membership=broken_membership, employee_number="EMP-002", first_name="Ravi", joining_date=date(2026, 1, 1))
        self.open_session(company=broken, employee=broken_employee)
        good = self.open_session()

        closed = auto_checkout_open_sessions(datetime(2026, 1, 2, 18, 31, tzinfo=dt_timezone.utc))

        self.assertEqual(closed, 1)
        good.refresh_from_db()
        self.assertIsNotNone(good.check_out_at)
