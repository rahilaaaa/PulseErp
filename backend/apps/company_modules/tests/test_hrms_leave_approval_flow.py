from datetime import date, timedelta
from unittest import mock

from django.core import mail
from django.test import TestCase
from django.test.utils import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.catalog import DEPARTMENT_MANAGER
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.notifications.models import Notification, NotificationPreference
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.models import Employee, LeaveRequest, LeaveType


def _next_monday(days_ahead=60):
    target = date.today() + timedelta(days=days_ahead)
    return target + timedelta(days=(7 - target.weekday()) % 7)


MONDAY = _next_monday()
FRIDAY = MONDAY + timedelta(days=4)
API = "/api/plugins/hrms/"


class LeaveFlowFixtures:
    """Company, HR, manager and employees for leave tests (shared)."""

    def setUp(self):
        self.company = self.make_company("Flow Co")
        self.other_company = self.make_company("Other Co")

        self.requester_user = self.make_user("requester@example.com", "Riya", "Requester")
        self.manager_user = self.make_user("manager@example.com", "Mona", "Manager")
        self.hr_user = self.make_user("hr@example.com", "Hari", "HR")
        self.plain_user = self.make_user("plain@example.com", "Pat", "Plain")

        self.requester_membership = self.make_membership(self.requester_user, self.company)
        self.manager_membership = self.make_membership(self.manager_user, self.company)
        self.hr_membership = self.make_membership(self.hr_user, self.company)
        self.plain_membership = self.make_membership(self.plain_user, self.company)

        ModuleCatalog.objects.create(
            key="hrms", name="HRMS", description="HRMS", version="1.0",
            status=ModuleCatalog.Status.AVAILABLE, is_registered=True, requires_subscription=False,
        )
        CompanyModule.objects.create(
            company=self.company, module_key="hrms", status=CompanyModule.Status.INSTALLED,
            is_enabled=True, installed_by=self.hr_user,
        )

        self.employee_role = self.make_role("employee", ["hrms.leave.view", "hrms.leave.request"])
        self.hr_role = self.make_role("hr", ["hrms.leave.view", "hrms.leave.request", "hrms.leave.decide", "hrms.employee.manage"])
        MembershipRole.objects.create(membership=self.requester_membership, role=self.employee_role)
        MembershipRole.objects.create(membership=self.manager_membership, role=self.employee_role)
        MembershipRole.objects.create(membership=self.plain_membership, role=self.employee_role)
        MembershipRole.objects.create(membership=self.hr_membership, role=self.hr_role)

        self.leave_type = LeaveType.objects.create(company=self.company, name="Casual Leave", annual_allocation="10.00")

        self.manager = Employee.objects.create(
            company=self.company, membership=self.manager_membership, employee_number="MGR-1",
            first_name="Mona", last_name="Manager", joining_date=date(2025, 1, 1),
        )
        self.requester = Employee.objects.create(
            company=self.company, membership=self.requester_membership, employee_number="EMP-1",
            first_name="Riya", last_name="Requester", joining_date=date(2025, 1, 1),
            reporting_manager=self.manager,
        )
        self.plain = Employee.objects.create(
            company=self.company, membership=self.plain_membership, employee_number="EMP-2",
            first_name="Pat", last_name="Plain", joining_date=date(2025, 1, 1),
        )

        self.client = APIClient()
        self.act_as(self.requester_user)

    # ---- helpers -------------------------------------------------------

    def make_company(self, name):
        return Company.objects.create(
            name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@example.com",
            phone="1234567890", address_line_1="Street", city="City", state="State", postal_code="12345",
            country="India", status=Company.Status.ACTIVE,
        )

    def make_user(self, email, first, last):
        return User.objects.create_user(email=email, password="TestPassword123!", first_name=first, last_name=last)

    def make_membership(self, user, company):
        return CompanyMembership.objects.create(user=user, company=company, status=CompanyMembership.Status.ACTIVE)

    def make_role(self, slug, codenames):
        role = CompanyRole.objects.create(company=self.company, name=slug.title(), slug=slug)
        for codename in codenames:
            permission, _ = Permission.objects.get_or_create(
                codename=codename,
                defaults={"name": codename, "module_key": "hrms", "source": Permission.Source.PLUGIN, "is_active": True},
            )
            RolePermission.objects.get_or_create(role=role, permission=permission)
        return role

    def act_as(self, user):
        membership = CompanyMembership.objects.get(user=user, company=self.company)
        self.client.force_authenticate(user=user, token={"company_id": self.company.id})
        return membership

    def payload(self, **overrides):
        data = {
            "leave_type_id": self.leave_type.id,
            "start_date": MONDAY.isoformat(),
            "end_date": FRIDAY.isoformat(),
            "reason": "Family visit",
            "reporting_manager_id": self.manager.id,
        }
        data.update(overrides)
        return data

    def submit(self, **overrides):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"{API}leave/requests/", self.payload(**overrides), format="json")

    def recipients(self):
        return sorted(address for message in mail.outbox for address in message.to)


class LeaveApprovalFlowTests(LeaveFlowFixtures, TestCase):
    # ---- manager choice on submit -----------------------------------------

    def test_chosen_reporting_manager_is_stored_and_returned(self):
        response = self.submit()

        self.assertEqual(response.status_code, 201, response.data)
        leave_request = LeaveRequest.objects.get(pk=response.data["id"])
        self.assertEqual(leave_request.reporting_manager, self.manager)
        self.assertEqual(response.data["reporting_manager_name"], "Mona Manager")

    def test_profile_manager_is_used_when_none_is_chosen(self):
        response = self.client.post(f"{API}leave/requests/", {
            "leave_type_id": self.leave_type.id,
            "start_date": MONDAY.isoformat(),
            "end_date": FRIDAY.isoformat(),
            "reason": "Family visit",
        }, format="json")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(LeaveRequest.objects.get(pk=response.data["id"]).reporting_manager, self.manager)

    def test_pending_request_without_any_manager_is_rejected(self):
        self.requester.reporting_manager = None
        self.requester.save(update_fields=["reporting_manager"])

        response = self.client.post(f"{API}leave/requests/", {
            "leave_type_id": self.leave_type.id,
            "start_date": MONDAY.isoformat(),
            "end_date": FRIDAY.isoformat(),
            "reason": "Family visit",
        }, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("reporting_manager", response.data)

    def test_manager_must_be_in_same_company(self):
        outsider = Employee.objects.create(
            company=self.other_company, employee_number="OUT-1", first_name="Out", joining_date=date(2025, 1, 1),
        )

        response = self.submit(reporting_manager_id=outsider.id)

        self.assertEqual(response.status_code, 400)
        self.assertIn("reporting_manager_id", response.data)

    def test_employee_cannot_be_their_own_manager(self):
        response = self.submit(reporting_manager_id=self.requester.id)

        self.assertEqual(response.status_code, 400)
        self.assertIn("reporting_manager", response.data)

    def test_inactive_manager_is_rejected(self):
        self.manager.employment_status = Employee.EmploymentStatus.INACTIVE
        self.manager.save(update_fields=["employment_status"])

        response = self.submit()

        self.assertEqual(response.status_code, 400)
        self.assertIn("reporting_manager", response.data)

    def test_manager_without_platform_access_is_rejected(self):
        unlinked = Employee.objects.create(
            company=self.company, employee_number="NOLOGIN", first_name="No", last_name="Login", joining_date=date(2025, 1, 1),
        )

        response = self.submit(reporting_manager_id=unlinked.id)

        self.assertEqual(response.status_code, 400)
        self.assertIn("reporting_manager", response.data)

    def test_reporting_manager_list_excludes_caller_and_unreachable_employees(self):
        Employee.objects.create(
            company=self.company, employee_number="NOLOGIN", first_name="No", last_name="Login", joining_date=date(2025, 1, 1),
        )

        response = self.client.get(f"{API}leave/reporting-managers/")

        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.data}
        # Caller excluded; the unlinked employee has no email, so excluded too.
        self.assertEqual(ids, {self.manager.id, self.plain.id})

    # ---- emails on submit ---------------------------------------------------

    def manager_wants_fyi_email(self):
        NotificationPreference.objects.create(
            user=self.manager_user, event_type="hrms.leave.team_update", in_app=True, email=True,
        )

    def test_submit_emails_hr_only_by_default(self):
        # The manager's notice is FYI; FYI emails are off unless chosen.
        response = self.submit()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.recipients(), ["hr@example.com"])
        self.assertEqual(mail.outbox[0].subject, "Leave request needs approval: Riya Requester")

    def test_submit_emails_manager_who_opted_in(self):
        self.manager_wants_fyi_email()

        self.submit()

        self.assertEqual(self.recipients(), sorted(["hr@example.com", "manager@example.com"]))
        self.assertIn("Riya Requester applied for leave", {message.subject for message in mail.outbox})

    def test_submit_creates_in_app_notifications(self):
        response = self.submit()

        hr_item = Notification.objects.get(recipient=self.hr_user)
        self.assertEqual(hr_item.event_type, "hrms.leave.approval_requested")
        self.assertEqual(hr_item.company, self.company)
        self.assertEqual(hr_item.link, f"/hrms/leave/approvals?request={response.data['id']}")
        manager_item = Notification.objects.get(recipient=self.manager_user)
        self.assertEqual(manager_item.event_type, "hrms.leave.team_update")
        self.assertFalse(Notification.objects.filter(recipient=self.requester_user).exists())
        self.assertFalse(Notification.objects.filter(recipient=self.plain_user).exists())

    def test_withdrawn_request_notifies_hr_and_manager(self):
        request_id = self.submit().data["id"]
        Notification.objects.all().delete()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"{API}leave/requests/{request_id}/cancel/", {}, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        withdrawn = Notification.objects.filter(event_type="hrms.leave.withdrawn")
        self.assertCountEqual([n.recipient for n in withdrawn], [self.hr_user, self.manager_user])

    def test_submit_succeeds_when_the_task_broker_is_down(self):
        from pulse_plugin_hrms.tasks import notify_leave_submitted

        with mock.patch.object(notify_leave_submitted, "delay", side_effect=ConnectionError("redis down")):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(f"{API}leave/requests/", self.payload(), format="json")

        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(LeaveRequest.objects.filter(employee=self.requester, status=LeaveRequest.Status.PENDING).exists())

    def test_no_email_is_sent_before_the_transaction_commits(self):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            response = self.client.post(f"{API}leave/requests/", self.payload(), format="json")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(callbacks)
        for callback in callbacks:
            callback()
        self.assertEqual(len(mail.outbox), 1)

    def test_auto_approved_leave_sends_decision_emails_not_hr_requests(self):
        self.leave_type.requires_approval = False
        self.leave_type.save(update_fields=["requires_approval"])

        response = self.submit()

        self.assertEqual(response.status_code, 201, response.data)
        self.assertNotIn("hr@example.com", self.recipients())
        self.assertEqual(self.recipients(), ["requester@example.com"])
        self.assertTrue(all("approved" in message.subject for message in mail.outbox))

    # ---- HR decision -------------------------------------------------------

    def create_pending(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201, response.data)
        mail.outbox.clear()
        return response.data["id"]

    def decide(self, request_id, action, comment=""):
        self.act_as(self.hr_user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"{API}leave/requests/{request_id}/{action}/", {"comment": comment}, format="json")

    def test_hr_approval_emails_employee(self):
        request_id = self.create_pending()

        response = self.decide(request_id, "approve")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.recipients(), ["requester@example.com"])
        self.assertTrue(all("approved" in message.subject for message in mail.outbox))
        decided = Notification.objects.get(event_type="hrms.leave.decided")
        self.assertEqual(decided.recipient, self.requester_user)
        self.assertEqual(decided.title, "Your leave request was approved")

    def test_hr_approval_emails_manager_who_opted_in(self):
        self.manager_wants_fyi_email()
        request_id = self.create_pending()

        self.decide(request_id, "approve")

        self.assertEqual(self.recipients(), sorted(["manager@example.com", "requester@example.com"]))

    def test_hr_rejection_emails_include_the_reason(self):
        request_id = self.create_pending()

        response = self.decide(request_id, "reject", comment="Team deadline")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.recipients(), ["requester@example.com"])
        self.assertTrue(all("rejected" in message.subject for message in mail.outbox))
        self.assertTrue(all("Team deadline" in message.body for message in mail.outbox))

    def test_employee_cannot_approve_their_own_leave(self):
        request_id = self.create_pending()
        self.act_as(self.requester_user)

        response = self.client.post(f"{API}leave/requests/{request_id}/approve/", {}, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(mail.outbox), 0)

    def test_department_manager_template_cannot_decide_leave(self):
        self.assertNotIn("hrms.leave.decide", set(DEPARTMENT_MANAGER))

    # ---- approval summary ---------------------------------------------------

    def test_summary_counts_requests_for_hr(self):
        first = self.create_pending()
        self.decide(first, "approve")
        self.act_as(self.requester_user)
        second = self.submit(start_date=(MONDAY + timedelta(days=14)).isoformat(), end_date=(MONDAY + timedelta(days=14)).isoformat())
        self.assertEqual(second.status_code, 201, second.data)
        self.act_as(self.hr_user)

        response = self.client.get(f"{API}leave/requests/summary/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"pending": 1, "approved": 1, "rejected": 0})

    def test_summary_is_forbidden_without_decision_permission(self):
        response = self.client.get(f"{API}leave/requests/summary/")

        self.assertEqual(response.status_code, 403)
