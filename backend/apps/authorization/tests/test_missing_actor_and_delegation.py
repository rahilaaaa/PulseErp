"""Missing-actor fail-closed behaviour and revocation-then-grant regression tests.

A user-initiated grant must never succeed because the actor is absent. Trusted internal
operations (trusted_assign_permissions_to_role, trusted_remove_permissions_from_role,
provision_company_system_roles) are exercised elsewhere and are deliberately not covered here.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DRFValidationError

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.membership_roles import replace_membership_roles
from apps.authorization.services.roles import replace_role_permissions
from apps.companies.models import Company
from apps.invitations.services.acceptance import accept_invitation
from apps.invitations.services.management import create_invitation
from apps.memberships.models import CompanyMembership, MembershipRole

REFUSED = (DjangoValidationError, DRFValidationError)


def make_company(name):
    return Company.objects.create(
        name=name,
        business_email=f"{name.lower().replace(' ', '')}@example.com",
        status=Company.Status.ACTIVE,
    )


def make_user(email):
    return User.objects.create_user(
        email=email,
        password="TestPassword123!",
        is_active=True,
        email_verified_at=timezone.now(),
    )


def make_member(company, email, role=CompanyMembership.Role.MEMBER, status=CompanyMembership.Status.ACTIVE):
    return CompanyMembership.objects.create(user=make_user(email), company=company, role=role, status=status)


def make_role(company, slug, codenames=()):
    role = CompanyRole.objects.create(company=company, name=slug.title(), slug=slug)
    for codename in codenames:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
    return role


class MissingActorTests(TestCase):
    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Missing Actor Co")
        self.owner = make_member(self.company, "owner@missing.test", CompanyMembership.Role.OWNER)
        self.target = make_member(self.company, "target@missing.test")
        self.custom = make_role(self.company, "custom", ["dashboard.view"])
        self.target_role = make_role(self.company, "target-role", ["dashboard.view"])
        self.billing_view = Permission.objects.get(codename="billing.view")

    def test_role_permission_grant_without_actor_is_refused(self):
        with self.assertRaises(REFUSED):
            replace_role_permissions(
                role=self.custom,
                permission_ids=[self.billing_view.pk],
                actor_user=None,
            )
        self.assertFalse(RolePermission.objects.filter(role=self.custom, permission=self.billing_view).exists())

    def test_role_permission_removal_without_actor_is_also_refused(self):
        # Fail closed even when the request only removes: a missing actor is never treated as trusted.
        with self.assertRaises(REFUSED):
            replace_role_permissions(role=self.custom, permission_ids=[], actor_user=None)
        self.assertTrue(RolePermission.objects.filter(role=self.custom).exists())

    def test_membership_role_assignment_without_actor_is_refused(self):
        with self.assertRaises(REFUSED):
            replace_membership_roles(membership=self.target, role_ids=[self.target_role.pk], actor_user=None)
        self.assertFalse(MembershipRole.objects.filter(membership=self.target).exists())

    def test_membership_role_removal_without_actor_is_also_refused(self):
        MembershipRole.objects.create(membership=self.target, role=self.target_role)
        with self.assertRaises(REFUSED):
            replace_membership_roles(membership=self.target, role_ids=[], actor_user=None)
        self.assertTrue(MembershipRole.objects.filter(membership=self.target, role=self.target_role).exists())

    def test_invitation_creation_without_inviter_is_refused(self):
        with self.assertRaises(REFUSED):
            create_invitation(
                company=self.company,
                email="new@missing.test",
                role_ids=[self.target_role.pk],
                invited_by=None,
            )

    def test_owner_actor_is_still_allowed(self):
        replace_role_permissions(
            role=self.custom,
            permission_ids=[self.billing_view.pk],
            actor_user=self.owner.user,
        )
        self.assertTrue(RolePermission.objects.filter(role=self.custom, permission=self.billing_view).exists())

        replace_membership_roles(membership=self.target, role_ids=[self.target_role.pk], actor_user=self.owner.user)
        self.assertTrue(MembershipRole.objects.filter(membership=self.target, role=self.target_role).exists())


class RevocationThenGrantTests(TestCase):
    """A revoked actor must not be able to grant, even with a stale view of its own privileges."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Revocation Co")
        self.actor = make_member(self.company, "actor@revoke.test", CompanyMembership.Role.ADMIN)
        self.role_manager = make_role(
            self.company,
            "role-manager",
            ["roles.permissions.update", "dashboard.view"],
        )
        MembershipRole.objects.create(membership=self.actor, role=self.role_manager)
        self.custom = make_role(self.company, "custom", [])
        self.target = make_member(self.company, "target@revoke.test")
        self.billing_view = Permission.objects.get(codename="billing.view")

    def test_grant_refused_after_actor_membership_is_removed(self):
        self.actor.status = CompanyMembership.Status.REMOVED
        self.actor.save(update_fields=["status"])

        with self.assertRaises(REFUSED):
            replace_role_permissions(
                role=self.custom,
                permission_ids=[self.billing_view.pk],
                actor_user=self.actor.user,
            )
        self.assertFalse(RolePermission.objects.filter(role=self.custom).exists())

    def test_grant_refused_after_actor_loses_the_role_that_gave_the_permission(self):
        # Actor holds dashboard.view only through role_manager. Remove that assignment, then try to grant it.
        MembershipRole.objects.filter(membership=self.actor, role=self.role_manager).delete()
        extra = make_role(self.company, "extra", ["dashboard.view"])

        with self.assertRaises(REFUSED):
            replace_membership_roles(
                membership=self.target,
                role_ids=[extra.pk],
                actor_user=self.actor.user,
            )
        self.assertFalse(MembershipRole.objects.filter(membership=self.target).exists())


class InvitationAcceptanceAuthorityTests(TestCase):
    """Acceptance re-checks the inviter's authority, so a revoked inviter cannot complete a grant."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Acceptance Co")
        self.owner = make_member(self.company, "owner@accept.test", CompanyMembership.Role.OWNER)
        self.invitee = make_user("invitee@accept.test")
        self.dashboard_role = make_role(self.company, "dashboard-role", ["dashboard.view"])

    def test_acceptance_refused_once_inviter_is_no_longer_an_active_member(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email=self.invitee.email,
            role_ids=[self.dashboard_role.pk],
            invited_by=self.owner.user,
        )
        self.owner.status = CompanyMembership.Status.REMOVED
        self.owner.save(update_fields=["status"])

        with self.assertRaises(REFUSED):
            accept_invitation(raw_token=raw_token, user=self.invitee)

        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)
        self.assertFalse(CompanyMembership.objects.filter(user=self.invitee, company=self.company).exists())

    def test_acceptance_succeeds_while_inviter_still_holds_the_permissions(self):
        _, raw_token = create_invitation(
            company=self.company,
            email=self.invitee.email,
            role_ids=[self.dashboard_role.pk],
            invited_by=self.owner.user,
        )

        membership = accept_invitation(raw_token=raw_token, user=self.invitee)

        self.assertTrue(MembershipRole.objects.filter(membership=membership, role=self.dashboard_role).exists())


class InactiveGrantDelegationTests(TestCase):
    """An inactive catalog row gives no effective right and must not block an otherwise valid role."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Inactive Grant Co")
        self.owner = make_member(self.company, "owner@inactive.test", CompanyMembership.Role.OWNER)
        self.target = make_member(self.company, "target@inactive.test")
        self.invitee = make_user("invitee@inactive.test")
        inactive = Permission.objects.create(
            codename="hrms.payroll.finalize", name="Finalize payroll", module_key="hrms",
            source=Permission.Source.PLUGIN, is_active=False,
        )
        self.role = make_role(self.company, "old-role", ["dashboard.view"])
        RolePermission.objects.create(role=self.role, permission=inactive)

    def test_owner_can_assign_role_with_inactive_grant(self):
        replace_membership_roles(
            membership=self.target, role_ids=[self.role.pk], actor_user=self.owner.user,
        )
        self.assertTrue(MembershipRole.objects.filter(membership=self.target, role=self.role).exists())

    def test_invitation_with_inactive_grant_can_be_created_and_accepted(self):
        _, raw_token = create_invitation(
            company=self.company, email=self.invitee.email,
            role_ids=[self.role.pk], invited_by=self.owner.user,
        )
        membership = accept_invitation(raw_token=raw_token, user=self.invitee)
        self.assertTrue(MembershipRole.objects.filter(membership=membership, role=self.role).exists())

    def test_removed_inviter_cannot_delegate_role_with_only_inactive_grants(self):
        RolePermission.objects.filter(role=self.role, permission__is_active=True).delete()
        _, raw_token = create_invitation(
            company=self.company, email=self.invitee.email,
            role_ids=[self.role.pk], invited_by=self.owner.user,
        )
        self.owner.status = CompanyMembership.Status.REMOVED
        self.owner.save(update_fields=["status"])

        with self.assertRaises(REFUSED):
            accept_invitation(raw_token=raw_token, user=self.invitee)
        self.assertFalse(CompanyMembership.objects.filter(user=self.invitee, company=self.company).exists())

    def test_deactivated_inviter_cannot_delegate_role_with_only_inactive_grants(self):
        RolePermission.objects.filter(role=self.role, permission__is_active=True).delete()
        _, raw_token = create_invitation(
            company=self.company, email=self.invitee.email,
            role_ids=[self.role.pk], invited_by=self.owner.user,
        )
        self.owner.user.is_active = False
        self.owner.user.save(update_fields=["is_active"])

        with self.assertRaises(REFUSED):
            accept_invitation(raw_token=raw_token, user=self.invitee)
        self.assertFalse(CompanyMembership.objects.filter(user=self.invitee, company=self.company).exists())
