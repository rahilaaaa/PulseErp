from django.core import mail
from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

from .. import core_events, email_outbox
from ..models import EmailOutbox


class DeliveryEligibilityTests(TestCase):
    """Permission-selected emails are checked again when they are sent."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)
        cls.company = Company.objects.create(name="Eligibility Co", business_email="eligibility@example.com", status=Company.Status.ACTIVE)

        cls.owner, _ = cls._member("owner@eligibility.test", CompanyMembership.Role.OWNER)
        cls.manager, cls.manager_membership = cls._member_with_role("manager@eligibility.test", "billing-managers", ["billing.manage"])
        cls.viewer, _ = cls._member_with_role("viewer@eligibility.test", "billing-viewers", ["billing.view"])
        cls.editor, _ = cls._member_with_role("editor@eligibility.test", "settings-editors", ["company.settings.update"])
        cls.plain, cls.plain_membership = cls._member("plain@eligibility.test")

    @classmethod
    def _member(cls, email, role=CompanyMembership.Role.MEMBER):
        user = User.objects.create_user(email=email, password="TestPassword123!")
        membership = CompanyMembership.objects.create(user=user, company=cls.company, role=role, status=CompanyMembership.Status.ACTIVE)
        return user, membership

    @classmethod
    def _member_with_role(cls, email, slug, codenames):
        user, membership = cls._member(email)
        role = CompanyRole.objects.create(company=cls.company, name=slug.title(), slug=slug)
        for codename in codenames:
            RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
        MembershipRole.objects.create(membership=membership, role=role)
        return user, membership

    def queue(self, user, event_type):
        email_outbox.queue(
            recipient_ids=[user.pk], event_type=event_type, company=self.company,
            title="Billing update", body="", link="/billing", dedupe_key=None,
        )
        return EmailOutbox.objects.get(recipient=user, event_type=event_type)

    def send_as_dispatcher_would(self, row):
        """Claim the row the way the dispatcher does, then deliver it."""
        claimed = [item for item in email_outbox.claim_due() if item.pk == row.pk]
        self.assertEqual(len(claimed), 1, "row should be claimable")
        return email_outbox.deliver(claimed[0])

    def test_eligible_recipient_receives_the_email(self):
        row = self.queue(self.manager, "billing.problem")
        self.assertEqual(self.send_as_dispatcher_would(row), "sent")
        self.assertEqual(len(mail.outbox), 1)

    def test_email_is_not_sent_after_billing_permission_is_revoked(self):
        row = self.queue(self.manager, "billing.problem")
        RolePermission.objects.filter(role__slug="billing-managers", permission__codename="billing.manage").delete()

        self.assertEqual(self.send_as_dispatcher_would(row), "failed")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(EmailOutbox.objects.get(pk=row.pk).status, EmailOutbox.Status.FAILED)

    def test_email_is_not_sent_after_membership_is_suspended(self):
        row = self.queue(self.manager, "billing.payment")
        CompanyMembership.objects.filter(pk=self.manager_membership.pk).update(status=CompanyMembership.Status.SUSPENDED)

        self.assertEqual(self.send_as_dispatcher_would(row), "failed")
        self.assertEqual(len(mail.outbox), 0)

    def test_membership_status_email_still_reaches_a_suspended_member(self):
        row = self.queue(self.plain, "users.membership_status")
        CompanyMembership.objects.filter(pk=self.plain_membership.pk).update(status=CompanyMembership.Status.SUSPENDED)

        self.assertEqual(self.send_as_dispatcher_would(row), "sent")
        self.assertEqual(len(mail.outbox), 1)

    def test_company_status_recipients_are_company_settings_update_holders(self):
        core_events.company_status_changed(self.company, actor=None)

        recipients = set(
            EmailOutbox.objects.filter(event_type="company.status_changed").values_list("recipient_id", flat=True)
        )
        self.assertEqual(recipients, {self.owner.pk, self.editor.pk})

    def test_viewer_is_not_a_company_status_recipient(self):
        core_events.company_status_changed(self.company, actor=None)

        self.assertFalse(
            EmailOutbox.objects.filter(event_type="company.status_changed", recipient=self.viewer).exists()
        )
