
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)
from apps.authorization.services.roles import (
    trusted_assign_permissions_to_role,
    trusted_remove_permissions_from_role,
    update_company_role,
    replace_role_permissions,
    delete_company_role,
)
from apps.companies.models import Company
from apps.invitations.models import Invitation, InvitationRole
from apps.memberships.models import CompanyMembership, MembershipRole


class RolePermissionServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(
            name="Test Company",
            industry="Technology",
            business_email="test@example.com",
            phone="+919876543210",
            address_line_1="123 Test Street",
            address_line_2="",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
            onboarding_completed=True,
        )

        # Delegating actor for user-initiated replacements: an owner of the company.
        cls.actor = User.objects.create_user(email="owner@example.com", password="TestPassword123!")
        CompanyMembership.objects.create(
            user=cls.actor,
            company=cls.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )

        cls.role = CompanyRole.objects.create(
            company=cls.company,
            name="HR Manager",
            slug="hr-manager",
        )

        cls.protected_role = CompanyRole.objects.create(
            company=cls.company,
            name="Company Admin",
            slug="company-admin",
            is_system=True,
            is_protected=True,
        )

        cls.system_role = CompanyRole.objects.create(
            company=cls.company,
            name="System Role",
            slug="system-role",
            is_system=True,
            is_protected=False,
        )

        cls.active_permission = Permission.objects.create(
            codename="hrms.employees.view",
            name="View employees",
            module_key="hrms",
            source=Permission.Source.PLUGIN,
            is_active=True,
        )

        cls.second_active_permission = Permission.objects.create(
            codename="hrms.employees.update",
            name="Update employees",
            module_key="hrms",
            source=Permission.Source.PLUGIN,
            is_active=True,
        )

        cls.inactive_permission = Permission.objects.create(
            codename="hrms.payroll.finalize",
            name="Finalize payroll",
            module_key="hrms",
            source=Permission.Source.PLUGIN,
            is_active=False,
        )

    def test_assigns_active_permission(self):
        assigned = trusted_assign_permissions_to_role(
            role=self.role,
            permission_ids=[self.active_permission.pk],
        )

        self.assertEqual(len(assigned), 1)

        self.assertTrue(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.active_permission,
            ).exists()
        )

    def test_rejects_inactive_permission(self):
        with self.assertRaises(ValidationError):
            trusted_assign_permissions_to_role(
                role=self.role,
                permission_ids=[self.inactive_permission.pk],
            )

        self.assertFalse(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.inactive_permission,
            ).exists()
        )

    def test_rejects_nonexistent_permission(self):
        with self.assertRaises(ValidationError):
            trusted_assign_permissions_to_role(
                role=self.role,
                permission_ids=[999999],
            )

    def test_duplicate_assignment_does_not_create_duplicates(self):
        trusted_assign_permissions_to_role(
            role=self.role,
            permission_ids=[self.active_permission.pk],
        )

        trusted_assign_permissions_to_role(
            role=self.role,
            permission_ids=[self.active_permission.pk],
        )

        self.assertEqual(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.active_permission,
            ).count(),
            1,
        )

    def test_removes_assigned_permission(self):
        trusted_assign_permissions_to_role(
            role=self.role,
            permission_ids=[self.active_permission.pk],
        )

        deleted_count = trusted_remove_permissions_from_role(
            role=self.role,
            permission_ids=[self.active_permission.pk],
        )

        self.assertEqual(deleted_count, 1)

        self.assertFalse(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.active_permission,
            ).exists()
        )

    # --------------------------------------------------
    # Role update tests
    # --------------------------------------------------

    def test_updates_custom_role_name_and_description(self):
        updated_role = update_company_role(
            role=self.role,
            name="Senior HR Manager",
            description="Manages the HR department",
        )

        self.assertEqual(updated_role.name, "Senior HR Manager")
        self.assertEqual(updated_role.slug, "senior-hr-manager")
        self.assertEqual(
            updated_role.description,
            "Manages the HR department",
        )

    def test_rejects_update_of_protected_role(self):
        with self.assertRaises(ValidationError):
            update_company_role(
                role=self.protected_role,
                name="Modified Admin",
            )

        self.protected_role.refresh_from_db()

        self.assertEqual(
            self.protected_role.name,
            "Company Admin",
        )

    def test_rejects_duplicate_role_slug(self):
        with self.assertRaises(ValidationError):
            update_company_role(
                role=self.role,
                name="Company Admin",
            )

        self.role.refresh_from_db()

        self.assertEqual(self.role.name, "HR Manager")

    # --------------------------------------------------
    # Permission replacement tests
    # --------------------------------------------------

    def test_replaces_role_permissions(self):
        RolePermission.objects.create(
            role=self.role,
            permission=self.active_permission,
        )

        result = replace_role_permissions(
            role=self.role,
            actor_user=self.actor,
            permission_ids=[self.second_active_permission.pk],
        )

        self.assertEqual(len(result), 1)

        self.assertTrue(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.second_active_permission,
            ).exists()
        )

        self.assertFalse(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.active_permission,
            ).exists()
        )

    def test_empty_permission_list_removes_all_permissions(self):
        RolePermission.objects.create(
            role=self.role,
            permission=self.active_permission,
        )

        replace_role_permissions(
            role=self.role,
            actor_user=self.actor,
            permission_ids=[],
        )

        self.assertFalse(
            RolePermission.objects.filter(
                role=self.role,
            ).exists()
        )

    def test_replacement_preserves_existing_inactive_grant(self):
        RolePermission.objects.create(role=self.role, permission=self.inactive_permission)
        RolePermission.objects.create(role=self.role, permission=self.active_permission)

        replace_role_permissions(role=self.role, actor_user=self.actor, permission_ids=[])

        self.assertTrue(RolePermission.objects.filter(
            role=self.role, permission=self.inactive_permission,
        ).exists())
        self.assertFalse(RolePermission.objects.filter(
            role=self.role, permission=self.active_permission,
        ).exists())

    def test_rejects_inactive_permission_during_replacement(self):
        RolePermission.objects.create(
            role=self.role,
            permission=self.active_permission,
        )

        with self.assertRaises(ValidationError):
            replace_role_permissions(
                role=self.role,
                actor_user=self.actor,
                permission_ids=[self.inactive_permission.pk],
            )

        # Original permissions must remain unchanged.
        self.assertTrue(
            RolePermission.objects.filter(
                role=self.role,
                permission=self.active_permission,
            ).exists()
        )

    def test_rejects_nonexistent_permission_during_replacement(self):
        with self.assertRaises(ValidationError):
            replace_role_permissions(
                role=self.role,
                actor_user=self.actor,
                permission_ids=[999999],
            )

    def test_rejects_duplicate_permission_ids(self):
        with self.assertRaises(ValidationError):
            replace_role_permissions(
                role=self.role,
                actor_user=self.actor,
                permission_ids=[
                    self.active_permission.pk,
                    self.active_permission.pk,
                ],
            )

    def test_rejects_permission_replacement_for_protected_role(self):
        with self.assertRaises(ValidationError):
            replace_role_permissions(
                role=self.protected_role,
                actor_user=self.actor,
                permission_ids=[self.active_permission.pk],
            )

    # --------------------------------------------------
    # Role deletion tests
    # --------------------------------------------------

    def test_deletes_unused_custom_role(self):
        role_id = self.role.pk

        result = delete_company_role(role=self.role)

        self.assertTrue(result)
        self.assertFalse(
            CompanyRole.objects.filter(pk=role_id).exists()
        )

    def test_rejects_deletion_of_protected_role(self):
        with self.assertRaises(ValidationError):
            delete_company_role(role=self.protected_role)

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=self.protected_role.pk,
            ).exists()
        )

    def test_rejects_deletion_of_system_role(self):
        with self.assertRaises(ValidationError):
            delete_company_role(role=self.system_role)

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=self.system_role.pk,
            ).exists()
        )

    def test_rejects_deletion_of_role_assigned_to_membership(self):
        user = User.objects.create_user(
            email="employee@example.com",
            password="TestPassword123!",
        )

        membership = CompanyMembership.objects.create(
            user=user,
            company=self.company,
            status=CompanyMembership.Status.ACTIVE,
        )

        MembershipRole.objects.create(
            membership=membership,
            role=self.role,
        )

        with self.assertRaises(ValidationError):
            delete_company_role(role=self.role)

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=self.role.pk,
            ).exists()
        )

    def test_rejects_deletion_of_role_assigned_to_invitation(self):
        inviter = User.objects.create_user(
            email="inviter@example.com",
            password="TestPassword123!",
        )

        invitation = Invitation.objects.create(
            company=self.company,
            email="newemployee@example.com",
            token_hash="test-invitation-token-hash",
            invited_by=inviter,
            expires_at=timezone.now() + timedelta(days=7),
        )

        InvitationRole.objects.create(
            invitation=invitation,
            role=self.role,
        )

        with self.assertRaises(ValidationError):
            delete_company_role(role=self.role)

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=self.role.pk,
            ).exists()
        )
