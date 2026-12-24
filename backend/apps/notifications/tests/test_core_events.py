"""Phase 4: notifications from core Pulse events."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group
from django.core import mail
from django.utils import timezone

from apps.billing.services.notifications import record_subscription_notification
from apps.companies.services import complete_company_onboarding
from apps.invitations.models import Invitation, InvitationRole
from apps.invitations.services.acceptance import accept_invitation
from apps.invitations.services.tokens import hash_invitation_token
from apps.memberships.models import CompanyMembership

from .. import core_events
from ..models import Notification
from .test_notifications import NotificationTestCase, grant, make_member, make_user


class UserEventTests(NotificationTestCase):
    def setUp(self):
        super().setUp()
        grant(self.alice_membership, "users.view", "users.update", "users.deactivate", "roles.assign", "roles.view")
        self.bob_membership = CompanyMembership.objects.get(user=self.bob, company=self.company)
        self.act_as(self.alice, self.company)

    def patch_bob(self, data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.patch(f"/api/memberships/members/{self.bob_membership.id}/", data, format="json")

    def test_role_change_notifies_the_member(self):
        from apps.authorization.models import CompanyRole

        role = CompanyRole.objects.create(company=self.company, name="Accountant", slug="accountant")

        response = self.patch_bob({"role_ids": [role.id]})

        self.assertEqual(response.status_code, 200, response.data)
        item = Notification.objects.get(event_type="users.roles_changed")
        self.assertEqual(item.recipient, self.bob)
        self.assertIn("Accountant", item.body)

    def test_suspension_is_emailed_and_reactivation_is_in_app(self):
        self.patch_bob({"status": "suspended"})

        self.assertFalse(Notification.objects.filter(recipient=self.bob).exists())
        self.assertEqual(mail.outbox[-1].to, ["bob@example.com"])
        self.assertIn("suspended", mail.outbox[-1].subject)

        self.patch_bob({"status": "active"})

        item = Notification.objects.get(recipient=self.bob, event_type="users.membership_status")
        self.assertIn("restored", item.title)

    def test_invitation_accepted_notifies_inviter(self):
        from apps.authorization.models import CompanyRole

        new_user = make_user("new@example.com", email_verified_at=timezone.now())
        invitation = Invitation.objects.create(
            company=self.company, email="new@example.com", token_hash=hash_invitation_token("tok"),
            invited_by=self.alice, expires_at=timezone.now() + timedelta(days=3),
        )
        InvitationRole.objects.create(
            invitation=invitation,
            role=CompanyRole.objects.create(company=self.company, name="Staff", slug="staff"),
        )

        with self.captureOnCommitCallbacks(execute=True):
            accept_invitation("tok", new_user)

        item = Notification.objects.get(event_type="users.invitation_accepted")
        self.assertEqual(item.recipient, self.alice)
        self.assertEqual(item.company, self.company)


class CompanyEventTests(NotificationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_user("ops@example.com")
        self.admin.groups.add(Group.objects.create(name="Platform Admin"))
        self.owner = make_user("owner@example.com")
        make_member(self.owner, self.company, role=CompanyMembership.Role.OWNER)
        from apps.authorization.models import Permission

        Permission.objects.get_or_create(codename="company.settings.update", defaults={"name": "x", "module_key": "core", "is_active": True})

    def test_platform_suspension_notifies_company_managers_by_email(self):
        self.client.force_authenticate(user=self.admin, token={})

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"/api/platform-admin/companies/{self.company.id}/suspend/")

        self.assertEqual(response.status_code, 200, response.data)
        item = Notification.objects.get(event_type="company.status_changed")
        self.assertEqual(item.recipient, self.owner)
        self.assertIn("owner@example.com", [m.to[0] for m in mail.outbox])

    def test_onboarding_notifies_platform_admins_only(self):
        self.company.onboarding_completed = False
        self.company.save()

        with self.captureOnCommitCallbacks(execute=True):
            complete_company_onboarding(self.company, self.owner)

        item = Notification.objects.get(event_type="platform.company_registered")
        self.assertEqual(item.recipient, self.admin)
        self.assertIsNone(item.company)


class ModuleAndBillingEventTests(NotificationTestCase):
    def setUp(self):
        super().setUp()
        grant(self.alice_membership, "modules.configure", "billing.manage")

    def test_module_change_notifies_configurers_except_actor(self):
        carol = make_user("carol@example.com")
        grant(make_member(carol, self.company), "modules.configure")

        with self.captureOnCommitCallbacks(execute=True):
            core_events.module_changed(self.company, "hrms", "disabled", actor=self.alice)

        item = Notification.objects.get(event_type="modules.changed")
        self.assertEqual(item.recipient, carol)
        self.assertEqual(item.title, "Hrms was disabled")

    def test_subscription_events_reach_billing_managers_once(self):
        from apps.billing.models import CompanyModuleSubscription
        from apps.plugin_manager.models import ModuleCatalog

        module = ModuleCatalog.objects.create(key="hrms", name="HRMS", description="", version="1", status=ModuleCatalog.Status.AVAILABLE)
        subscription = CompanyModuleSubscription.objects.create(
            company=self.company, module=module, billing_cycle="monthly", price_amount=Decimal("100.00"),
            status=CompanyModuleSubscription.Status.ACTIVE,
        )
        admin = make_user("ops@example.com")
        admin.groups.add(Group.objects.create(name="Platform Admin"))

        for _ in range(2):  # a retried webhook records the same event twice
            with self.captureOnCommitCallbacks(execute=True):
                record_subscription_notification(subscription, "payment_failure", "payment_failure:ref-1")

        problem = Notification.objects.get(event_type="billing.problem")
        self.assertEqual(problem.recipient, self.alice)
        self.assertEqual(problem.title, "Payment failed for HRMS")
        platform = Notification.objects.get(event_type="platform.payment_failed")
        self.assertEqual(platform.recipient, admin)
        self.assertIsNone(platform.company)
