from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from apps.authorization.models import CompanyRole, Permission
from apps.authorization.services.roles import (
    trusted_assign_permissions_to_role,
    delete_company_role,
    replace_role_permissions,
    update_company_role,
)
from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership


def make_company(name):
    return Company.objects.create(name=name, business_email=f"{name.lower().replace(' ', '')}@example.com", status=Company.Status.ACTIVE)


class RoleEditingRulesTests(TestCase):
    """is_protected governs edits; deleting any system role stays blocked."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_core_permissions", verbosity=0)
        cls.company = make_company("Roles Co")
        cls.actor = User.objects.create_user(email="owner@roles.test", password="TestPassword123!")
        CompanyMembership.objects.create(user=cls.actor, company=cls.company, role=CompanyMembership.Role.OWNER, status=CompanyMembership.Status.ACTIVE)
        cls.permission_ids = list(
            Permission.objects.filter(codename__in=["dashboard.view", "company.settings.update"]).values_list("pk", flat=True)
        )

    def role(self, slug, *, is_system=False, is_protected=False):
        return CompanyRole.objects.create(
            company=self.company, name=slug.replace("-", " ").title(), slug=slug,
            is_system=is_system, is_protected=is_protected,
        )

    def test_protected_company_admin_rejects_every_edit(self):
        protected = self.role("company-admin", is_system=True, is_protected=True)

        with self.assertRaises(ValidationError):
            update_company_role(role=protected, name="Renamed")
        with self.assertRaises(ValidationError):
            replace_role_permissions(role=protected, permission_ids=self.permission_ids, actor_user=self.actor)
        with self.assertRaises(ValidationError):
            trusted_assign_permissions_to_role(role=protected, permission_ids=self.permission_ids[:1])
        with self.assertRaises(ValidationError):
            delete_company_role(role=protected)

    def test_synthetic_legacy_admin_permissions_and_name_can_be_edited(self):
        legacy_admin = self.role("legacy-admin", is_system=True, is_protected=False)

        replace_role_permissions(role=legacy_admin, permission_ids=self.permission_ids, actor_user=self.actor)
        self.assertEqual(legacy_admin.role_permissions.count(), 2)

        renamed = update_company_role(role=legacy_admin, name="Legacy Staff")
        self.assertEqual(renamed.name, "Legacy Staff")

    def test_synthetic_basic_member_permissions_can_be_edited(self):
        basic_member = self.role("basic-member", is_system=True, is_protected=False)
        trusted_assign_permissions_to_role(role=basic_member, permission_ids=self.permission_ids[:1])
        replace_role_permissions(role=basic_member, permission_ids=self.permission_ids[1:], actor_user=self.actor)
        self.assertEqual(list(basic_member.role_permissions.values_list("permission_id", flat=True)), self.permission_ids[1:])

    def test_non_protected_system_roles_cannot_be_deleted(self):
        for slug in ("legacy-admin", "basic-member"):
            role = self.role(slug, is_system=True, is_protected=False)
            with self.assertRaises(ValidationError):
                delete_company_role(role=role)
            self.assertTrue(CompanyRole.objects.filter(pk=role.pk).exists())

    def test_custom_role_can_be_edited_and_deleted(self):
        custom = self.role("custom-team")
        replace_role_permissions(role=custom, permission_ids=self.permission_ids, actor_user=self.actor)
        update_company_role(role=custom, name="Custom Team")
        delete_company_role(role=custom)
        self.assertFalse(CompanyRole.objects.filter(pk=custom.pk).exists())
