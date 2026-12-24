from importlib import import_module

from django.apps import apps as registry
from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import User
from apps.authorization.access import get_company_permissions
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.provisioning import SYSTEM_ROLE_DEFINITIONS, provision_company_system_roles
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole

registration = import_module("apps.authorization.migrations.0006_billing_permissions")
legacy = import_module("apps.authorization.migrations.0007_legacy_admin_billing_transition")

BILLING = {"billing.view", "billing.manage"}


def make_company(name):
    return Company.objects.create(name=name, business_email=f"{name.lower().replace(' ', '')}@example.com", status=Company.Status.ACTIVE)


def make_member(company, email, role=CompanyMembership.Role.MEMBER, status=CompanyMembership.Status.ACTIVE):
    user = User.objects.create_user(email=email, password="TestPassword123!")
    return CompanyMembership.objects.create(user=user, company=company, role=role, status=status)


def make_role(company, slug, codenames=(), *, is_system=False, is_protected=False):
    role = CompanyRole.objects.create(company=company, name=slug.replace("-", " ").title(), slug=slug, is_system=is_system, is_protected=is_protected)
    for codename in codenames:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(codename=codename))
    return role


class BillingRegistrationTests(TestCase):
    def test_seed_registers_active_core_billing_rows(self):
        call_command("seed_core_permissions", verbosity=0)
        for codename in BILLING:
            permission = Permission.objects.get(codename=codename)
            self.assertTrue(permission.is_active)
            self.assertEqual(permission.source, Permission.Source.CORE)
            self.assertEqual(permission.module_key, "core")

    def test_registration_is_idempotent(self):
        registration.register_billing_permissions(registry)
        registration.register_billing_permissions(registry)
        for codename in BILLING:
            self.assertEqual(Permission.objects.filter(codename=codename).count(), 1)

    def test_registration_refuses_rows_owned_by_another_source(self):
        Permission.objects.filter(codename="billing.view").update(source="plugin", module_key="billing_plugin")
        with self.assertRaises(RuntimeError):
            registration.register_billing_permissions(registry)

    def test_company_admin_policy_includes_billing_pair(self):
        policy = SYSTEM_ROLE_DEFINITIONS["owner"]["permissions"]
        self.assertTrue(BILLING.issubset(policy))


class ProtectedRoleProvisioningTests(TestCase):
    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)

    def test_new_company_admin_receives_policy_including_billing(self):
        company = make_company("Fresh Co")
        provision_company_system_roles(company=company)

        role = CompanyRole.objects.get(company=company, slug="company-admin")
        held = set(RolePermission.objects.filter(role=role).values_list("permission__codename", flat=True))
        self.assertTrue(BILLING.issubset(held))
        self.assertTrue(held.issubset(SYSTEM_ROLE_DEFINITIONS["owner"]["permissions"]))

    def test_provisioning_is_idempotent(self):
        company = make_company("Repeat Co")
        provision_company_system_roles(company=company)
        before = RolePermission.objects.filter(role__company=company).count()
        provision_company_system_roles(company=company)
        self.assertEqual(RolePermission.objects.filter(role__company=company).count(), before)

    def test_protected_grant_is_additive_idempotent_and_keeps_existing_grants(self):
        company = make_company("Existing Co")
        role = make_role(company, "company-admin", ["dashboard.view", "company.settings.view"], is_system=True, is_protected=True)

        registration.grant_company_admin(registry)
        registration.grant_company_admin(registry)

        held = set(RolePermission.objects.filter(role=role).values_list("permission__codename", flat=True))
        self.assertEqual(held, {"dashboard.view", "company.settings.view"} | BILLING)

    def test_reverse_removes_only_billing_grants_and_keeps_others(self):
        company = make_company("Reverse Co")
        role = make_role(company, "company-admin", ["dashboard.view"], is_system=True, is_protected=True)
        registration.grant_company_admin(registry)

        registration.revoke_company_admin(registry)

        held = set(RolePermission.objects.filter(role=role).values_list("permission__codename", flat=True))
        self.assertEqual(held, {"dashboard.view"})
        self.assertFalse(Permission.objects.get(codename="billing.view").is_active)


class LegacyAdminTransitionTests(TestCase):
    """Synthetic legacy administrators. Shared roles must not receive billing access."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company_a = make_company("Legacy A")
        self.company_b = make_company("Legacy B")

        self.shared_role = make_role(self.company_a, "operations", ["dashboard.view"])
        self.admin_a = make_member(self.company_a, "admin-a@legacy.test", CompanyMembership.Role.ADMIN)
        self.member_a = make_member(self.company_a, "member-a@legacy.test")
        MembershipRole.objects.create(membership=self.admin_a, role=self.shared_role)
        MembershipRole.objects.create(membership=self.member_a, role=self.shared_role)

        self.pending_admin_a = make_member(
            self.company_a, "pending-admin-a@legacy.test", CompanyMembership.Role.ADMIN, CompanyMembership.Status.PENDING,
        )
        self.admin_b = make_member(self.company_b, "admin-b@legacy.test", CompanyMembership.Role.ADMIN)
        self.member_b = make_member(self.company_b, "member-b@legacy.test")

    def permissions_of(self, membership):
        return get_company_permissions(user=membership.user, company=membership.company)

    def test_only_admin_memberships_receive_billing_access(self):
        legacy.grant_legacy_admin_billing(registry)

        self.assertTrue(BILLING.issubset(self.permissions_of(self.admin_a)))
        self.assertTrue(BILLING.issubset(self.permissions_of(self.admin_b)))
        self.assertFalse(BILLING & self.permissions_of(self.member_a), "shared role holder must not gain billing")
        self.assertFalse(BILLING & self.permissions_of(self.member_b))

    def test_shared_role_is_not_granted_billing(self):
        legacy.grant_legacy_admin_billing(registry)
        held = set(RolePermission.objects.filter(role=self.shared_role).values_list("permission__codename", flat=True))
        self.assertEqual(held, {"dashboard.view"})

    def test_pending_admin_gains_billing_only_when_activated(self):
        legacy.grant_legacy_admin_billing(registry)
        self.assertFalse(BILLING & self.permissions_of(self.pending_admin_a))

        self.pending_admin_a.status = CompanyMembership.Status.ACTIVE
        self.pending_admin_a.save(update_fields=["status"])
        self.assertTrue(BILLING.issubset(self.permissions_of(self.pending_admin_a)))

    def test_each_company_gets_its_own_legacy_role(self):
        legacy.grant_legacy_admin_billing(registry)
        roles = CompanyRole.objects.filter(slug=legacy.LEGACY_ADMIN_ROLE_SLUG)
        self.assertEqual(roles.count(), 2)
        self.assertEqual(set(roles.values_list("company_id", flat=True)), {self.company_a.pk, self.company_b.pk})

        admin_a_roles = set(MembershipRole.objects.filter(membership=self.admin_a).values_list("role__company_id", flat=True))
        self.assertEqual(admin_a_roles, {self.company_a.pk})

    def test_second_run_refuses_instead_of_reusing_the_role(self):
        from django.db import transaction

        legacy.grant_legacy_admin_billing(registry)
        counts = (
            CompanyRole.objects.count(),
            RolePermission.objects.count(),
            MembershipRole.objects.count(),
        )

        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                legacy.grant_legacy_admin_billing(registry)
        self.assertEqual(
            (CompanyRole.objects.count(), RolePermission.objects.count(), MembershipRole.objects.count()),
            counts,
        )

    def test_refuses_to_repurpose_a_system_role_with_the_legacy_slug(self):
        make_role(self.company_b, legacy.LEGACY_ADMIN_ROLE_SLUG, is_system=True)
        with self.assertRaises(RuntimeError):
            legacy.grant_legacy_admin_billing(registry)

    def test_requires_registered_billing_permissions(self):
        Permission.objects.filter(codename="billing.manage").delete()
        with self.assertRaises(RuntimeError):
            legacy.grant_legacy_admin_billing(registry)

    def test_reverse_removes_only_the_transition_role_and_its_assignments(self):
        legacy.grant_legacy_admin_billing(registry)
        legacy.revoke_legacy_admin_billing(registry)

        self.assertFalse(CompanyRole.objects.filter(slug=legacy.LEGACY_ADMIN_ROLE_SLUG).exists())
        self.assertTrue(MembershipRole.objects.filter(membership=self.member_a, role=self.shared_role).exists())
        self.assertTrue(MembershipRole.objects.filter(membership=self.admin_a, role=self.shared_role).exists())


class LegacyRoleCollisionTests(TestCase):
    """A person-made custom role must never be repurposed or have its holders granted billing."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Collision Co")
        self.admin = make_member(self.company, "admin@collision.test", CompanyMembership.Role.ADMIN)
        self.holder = make_member(self.company, "holder@collision.test")
        self.human_role = CompanyRole.objects.create(
            company=self.company,
            name="Legacy Billing Administrators",
            slug=legacy.LEGACY_ADMIN_ROLE_SLUG,
            description="Created by an administrator.",
        )
        MembershipRole.objects.create(membership=self.holder, role=self.human_role)

    def test_refuses_custom_role_with_legacy_slug_that_migration_did_not_create(self):
        with self.assertRaises(RuntimeError):
            legacy.grant_legacy_admin_billing(registry)
        self.assertFalse(BILLING & get_company_permissions(user=self.holder.user, company=self.company))
        self.assertFalse(RolePermission.objects.filter(role=self.human_role).exists())

    def test_reverse_keeps_person_made_role_and_its_assignments(self):
        legacy.revoke_legacy_admin_billing(registry)
        self.assertTrue(CompanyRole.objects.filter(pk=self.human_role.pk).exists())
        self.assertTrue(MembershipRole.objects.filter(membership=self.holder, role=self.human_role).exists())

    def test_grant_never_reuses_an_existing_role_with_the_slug(self):
        from django.db import transaction

        MembershipRole.objects.filter(role=self.human_role).delete()
        self.human_role.delete()
        legacy.grant_legacy_admin_billing(registry)
        self.assertTrue(BILLING.issubset(get_company_permissions(user=self.admin.user, company=self.company)))

        # Same slug and same description present again: still refused, never reused.
        CompanyRole.objects.filter(company=self.company, slug=legacy.LEGACY_ADMIN_ROLE_SLUG).update(
            description=legacy.LEGACY_ADMIN_ROLE_DESCRIPTION,
        )
        with self.assertRaises(RuntimeError), transaction.atomic():
            legacy.grant_legacy_admin_billing(registry)


class ReservedRoleNameTests(TestCase):
    """Users cannot create or take the migration-owned slug, so a slug match identifies its owner."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Reserved Co")
        self.custom = make_role(self.company, "ops-team", ["dashboard.view"])

    def test_create_serializer_rejects_reserved_name(self):
        from apps.authorization.serializers import CreateCompanyRoleSerializer

        serializer = CreateCompanyRoleSerializer(
            data={"name": "Legacy Billing Administrators"}, context={"company": self.company},
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)

    def test_rename_to_reserved_slug_is_refused(self):
        from django.core.exceptions import ValidationError
        from apps.authorization.services.roles import update_company_role

        with self.assertRaises(ValidationError):
            update_company_role(role=self.custom, name="Legacy Billing Administrators")
        self.custom.refresh_from_db()
        self.assertEqual(self.custom.slug, "ops-team")

    def test_system_slug_is_reserved_too(self):
        from apps.authorization.reserved import is_reserved_role_slug

        self.assertTrue(is_reserved_role_slug("company-admin"))
        self.assertTrue(is_reserved_role_slug(legacy.LEGACY_ADMIN_ROLE_SLUG))
        self.assertFalse(is_reserved_role_slug("ops-team"))


class LegacyReverseSafetyTests(TestCase):
    """Reversal removes only what the forward step granted."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Reverse Co")
        self.admin = make_member(self.company, "admin@reverse.test", CompanyMembership.Role.ADMIN)
        legacy.grant_legacy_admin_billing(registry)
        self.legacy_role = CompanyRole.objects.get(company=self.company, slug=legacy.LEGACY_ADMIN_ROLE_SLUG)

    def test_reverse_keeps_permissions_and_members_an_administrator_added(self):
        extra_perm = Permission.objects.get(codename="dashboard.view")
        RolePermission.objects.create(role=self.legacy_role, permission=extra_perm)
        member = make_member(self.company, "member@reverse.test")
        MembershipRole.objects.create(membership=member, role=self.legacy_role)

        legacy.revoke_legacy_admin_billing(registry)

        self.legacy_role.refresh_from_db()
        self.assertEqual(
            set(RolePermission.objects.filter(role=self.legacy_role).values_list("permission__codename", flat=True)),
            {"dashboard.view"},
        )
        self.assertFalse(MembershipRole.objects.filter(membership=self.admin, role=self.legacy_role).exists())
        self.assertTrue(MembershipRole.objects.filter(membership=member, role=self.legacy_role).exists())
        self.assertFalse(BILLING & get_company_permissions(user=self.admin.user, company=self.company))

    def test_exact_description_alone_does_not_authorise_reversal(self):
        # Same slug and exact description, but a system role: reversal must not touch its grants or holders.
        other_company = make_company("Lookalike Co")
        lookalike = CompanyRole.objects.create(
            company=other_company,
            name="Legacy Billing Administrators",
            slug=legacy.LEGACY_ADMIN_ROLE_SLUG,
            description=legacy.LEGACY_ADMIN_ROLE_DESCRIPTION,
            is_system=True,
        )
        RolePermission.objects.create(role=lookalike, permission=Permission.objects.get(codename="billing.view"))
        admin = make_member(other_company, "admin@lookalike.test", CompanyMembership.Role.ADMIN)
        MembershipRole.objects.create(membership=admin, role=lookalike)

        legacy.revoke_legacy_admin_billing(registry)

        self.assertTrue(RolePermission.objects.filter(role=lookalike, permission__codename="billing.view").exists())
        self.assertTrue(MembershipRole.objects.filter(membership=admin, role=lookalike).exists())


class MigrationDeploymentGateTests(TestCase):
    """The gate step at the end of migration 0007 must abort on each incomplete condition."""

    def setUp(self):
        call_command("seed_core_permissions", verbosity=0)
        self.company = make_company("Gate Co")
        provision_company_system_roles(company=self.company)
        self.admin = make_member(self.company, "admin@gate.test", CompanyMembership.Role.ADMIN)
        legacy.grant_legacy_admin_billing(registry)

    def test_ready_state_passes(self):
        legacy.verify_billing_ready(registry)

    def test_missing_billing_permission_row_aborts(self):
        RolePermission.objects.filter(permission__codename="billing.view").delete()
        Permission.objects.filter(codename="billing.view").delete()
        with self.assertRaises(RuntimeError):
            legacy.verify_billing_ready(registry)

    def test_inactive_billing_permission_row_aborts(self):
        Permission.objects.filter(codename="billing.manage").update(is_active=False)
        with self.assertRaises(RuntimeError):
            legacy.verify_billing_ready(registry)

    def test_missing_protected_company_admin_grant_aborts(self):
        RolePermission.objects.filter(
            role__company=self.company, role__slug="company-admin", permission__codename="billing.manage",
        ).delete()
        with self.assertRaises(RuntimeError):
            legacy.verify_billing_ready(registry)

    def test_incomplete_legacy_transition_aborts(self):
        MembershipRole.objects.filter(membership=self.admin).delete()
        with self.assertRaises(RuntimeError):
            legacy.verify_billing_ready(registry)
