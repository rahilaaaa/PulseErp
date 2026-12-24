
from rest_framework import status
from rest_framework.test import APITestCase
from django.conf import settings
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from apps.accounts.models import User
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)
from apps.companies.models import Company
from apps.memberships.models import (
    CompanyMembership,
    MembershipRole,
)


class CompanyMembershipAPITests(APITestCase):


    def setUp(self):
        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        # Create users.
        self.admin_user = self.create_user("admin@example.com")
        self.limited_user = self.create_user("limited@example.com")
        self.member_user = self.create_user("member@example.com")

        # Create memberships.
        self.admin_membership = self.create_membership(
            self.admin_user,
            self.company,
        )

        self.limited_membership = self.create_membership(
            self.limited_user,
            self.company,
        )

        self.target_membership = self.create_membership(
            self.member_user,
            self.company,
        )

        # Create company roles.
        self.admin_role = self.create_role(
            self.company,
            "Company Admin",
            "company-admin",
            is_protected=True,
        )

        self.limited_role = self.create_role(
            self.company,
            "Membership Manager",
            "membership-manager",
        )

        self.employee_role = self.create_role(
            self.company,
            "Employee",
            "employee",
        )

        self.extra_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        self.other_company_role = self.create_role(
            self.other_company,
            "Other Company Role",
            "other-company-role",
        )

        # Assign roles to memberships.
        self.assign_role(self.admin_membership, self.admin_role)
        self.assign_role(self.limited_membership, self.limited_role)
        self.assign_role(self.target_membership, self.employee_role)

        # Register required permissions.
        self.permissions = {
            codename: self.create_permission(codename)
            for codename in [
                "users.view",
                "users.update",
                "users.deactivate",
                "roles.assign",
            ]
        }

        # Company Admin permissions.
        self.assign_permissions(
            self.admin_role,
            [
                "users.view",
                "users.update",
                "users.deactivate",
                "roles.assign",
            ],
        )

        # Membership Manager permissions.
        self.assign_permissions(
            self.limited_role,
            [
                "users.view",
                "users.update",
            ],
        )

        # Employee permissions.
        self.assign_permissions(
            self.employee_role,
            ["users.view"],
        )

        self.client.force_authenticate(user=None)

    # ---------------------------------------------------------
    # FACTORY HELPERS
    # ---------------------------------------------------------

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
        )

    def create_company(self, name):
        email_prefix = name.lower().replace(" ", "")

        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=f"{email_prefix}@example.com",
            phone="1234567890",
            address_line_1="123 Test Street",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def create_membership(self, user, company):
        return CompanyMembership.objects.create(
            user=user,
            company=company,
            status=CompanyMembership.Status.ACTIVE,
        )

    def create_role(
        self,
        company,
        name,
        slug,
        is_protected=False,
    ):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
            is_system=is_protected,
            is_protected=is_protected,
        )

    def create_permission(self, codename):
        return Permission.objects.create(
            codename=codename,
            name=codename.replace(".", " ").title(),
            module_key="core",
            source=Permission.Source.CORE,
            is_active=True,
        )

    def assign_role(self, membership, role):
        return MembershipRole.objects.create(
            membership=membership,
            role=role,
        )

    def assign_permissions(self, role, codenames):
        RolePermission.objects.bulk_create(
            [
                RolePermission(
                    role=role,
                    permission=self.permissions[codename],
                )
                for codename in codenames
            ]
        )

    def authenticate_as(self, user):
        refresh = RefreshToken.for_user(user)
        refresh["company_id"] = self.company.pk

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}"
        )

    # ---------------------------------------------------------
    # URL HELPERS
    # ---------------------------------------------------------

    def members_url(self):
        return "/api/memberships/members/"

    def member_detail_url(self, membership):
        return f"/api/memberships/members/{membership.pk}/"

    def company_context_url(self):
        return "/api/memberships/company-context/"

    def select_company_url(self):
        return "/api/memberships/select-company/"

    def refresh_token_url(self):
        return "/api/accounts/token/refresh/"

    def patch_member(self, membership, data):
        return self.client.patch(
            self.member_detail_url(membership),
            data,
            format="json",
        )

    # ---------------------------------------------------------
    # MEMBERSHIP UPDATE TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_update_regular_member(self):
        self.authenticate_as(self.admin_user)

        response = self.patch_member(
            self.target_membership,
            {"status": "active"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_limited_custom_role_can_update_regular_member_status(self):
        self.authenticate_as(self.limited_user)

        response = self.patch_member(
            self.target_membership,
            {"status": "active"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_limited_custom_role_cannot_suspend_member(self):
        self.authenticate_as(self.limited_user)

        response = self.patch_member(
            self.target_membership,
            {"status": "suspended"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.target_membership.refresh_from_db()

        self.assertEqual(
            self.target_membership.status,
            CompanyMembership.Status.ACTIVE,
        )

    def test_limited_custom_role_cannot_assign_roles(self):
        self.authenticate_as(self.limited_user)

        response = self.patch_member(
            self.target_membership,
            {"role_ids": [self.extra_role.pk]},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            MembershipRole.objects.filter(
                membership=self.target_membership,
                role=self.extra_role,
            ).exists()
        )

    def test_company_admin_can_assign_multiple_roles(self):
        self.authenticate_as(self.admin_user)

        response = self.patch_member(
            self.target_membership,
            {
                "role_ids": [
                    self.employee_role.pk,
                    self.extra_role.pk,
                ]
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        assigned_ids = set(
            MembershipRole.objects.filter(
                membership=self.target_membership,
            ).values_list(
                "role_id",
                flat=True,
            )
        )

        self.assertEqual(
            assigned_ids,
            {
                self.employee_role.pk,
                self.extra_role.pk,
            },
        )

    def test_company_admin_can_suspend_regular_member(self):
        self.authenticate_as(self.admin_user)

        response = self.patch_member(
            self.target_membership,
            {"status": "suspended"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.target_membership.refresh_from_db()

        self.assertEqual(
            self.target_membership.status,
            CompanyMembership.Status.SUSPENDED,
        )

    def test_user_cannot_modify_own_membership(self):
        self.authenticate_as(self.admin_user)

        response = self.patch_member(
            self.admin_membership,
            {"status": "active"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_protected_company_admin_membership_cannot_be_modified(self):
        protected_user = self.create_user("protected@example.com")

        protected_membership = self.create_membership(
            protected_user,
            self.company,
        )

        self.assign_role(
            protected_membership,
            self.admin_role,
        )

        # Create a second admin because self-modification is prohibited.
        second_admin = self.create_user("second-admin@example.com")

        second_admin_membership = self.create_membership(
            second_admin,
            self.company,
        )

        second_admin_role = self.create_role(
            self.company,
            "Second Admin",
            "second-admin",
        )

        self.assign_role(
            second_admin_membership,
            second_admin_role,
        )

        self.assign_permissions(
            second_admin_role,
            [
                "users.update",
                "users.deactivate",
                "roles.assign",
            ],
        )

        self.authenticate_as(second_admin)

        response = self.patch_member(
            protected_membership,
            {"status": "suspended"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_cross_company_role_id_is_rejected(self):
        self.authenticate_as(self.admin_user)

        response = self.patch_member(
            self.target_membership,
            {"role_ids": [self.other_company_role.pk]},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertTrue(
            MembershipRole.objects.filter(
                membership=self.target_membership,
                role=self.employee_role,
            ).exists()
        )

    def test_user_without_required_permission_cannot_update_member(self):
        self.authenticate_as(self.member_user)

        response = self.patch_member(
            self.target_membership,
            {"status": "active"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ---------------------------------------------------------
    # ASSIGNED ROLES RESPONSE TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_list_members_with_assigned_roles(self):
        self.authenticate_as(self.admin_user)

        response = self.client.get(self.members_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        target_data = next(
            (
                item
                for item in response.data
                if item["id"] == self.target_membership.pk
            ),
            None,
        )

        self.assertIsNotNone(target_data)

        self.assertIn(
            "assigned_roles",
            target_data,
        )

        self.assertEqual(
            target_data["assigned_roles"],
            [
                {
                    "id": self.employee_role.pk,
                    "name": "Employee",
                    "slug": "employee",
                }
            ],
        )

    def test_company_admin_can_retrieve_member_with_multiple_roles(self):
        self.assign_role(
            self.target_membership,
            self.extra_role,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            self.member_detail_url(self.target_membership),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        returned_role_ids = {
            role["id"]
            for role in response.data["assigned_roles"]
        }

        self.assertEqual(
            returned_role_ids,
            {
                self.employee_role.pk,
                self.extra_role.pk,
            },
        )

    def test_member_response_returns_empty_assigned_roles(self):
        MembershipRole.objects.filter(
            membership=self.target_membership,
        ).delete()

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            self.member_detail_url(self.target_membership),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["assigned_roles"],
            [],
        )

    def test_role_changes_are_reflected_in_member_response(self):
        self.authenticate_as(self.admin_user)

        patch_response = self.patch_member(
            self.target_membership,
            {
                "role_ids": [
                    self.employee_role.pk,
                    self.extra_role.pk,
                ]
            },
        )

        self.assertEqual(
            patch_response.status_code,
            status.HTTP_200_OK,
        )

        get_response = self.client.get(
            self.member_detail_url(self.target_membership),
        )

        self.assertEqual(
            get_response.status_code,
            status.HTTP_200_OK,
        )

        returned_role_ids = {
            role["id"]
            for role in get_response.data["assigned_roles"]
        }

        self.assertEqual(
            returned_role_ids,
            {
                self.employee_role.pk,
                self.extra_role.pk,
            },
        )

    def test_member_without_users_view_cannot_list_members(self):
        restricted_role = self.create_role(
            self.company,
            "Restricted Member",
            "restricted-member",
        )

        restricted_user = self.create_user(
            "restricted@example.com"
        )

        restricted_membership = self.create_membership(
            restricted_user,
            self.company,
        )

        self.assign_role(
            restricted_membership,
            restricted_role,
        )

        self.authenticate_as(restricted_user)

        response = self.client.get(self.members_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_member_without_users_view_cannot_retrieve_member(self):
        restricted_role = self.create_role(
            self.company,
            "Restricted Member",
            "restricted-member",
        )

        restricted_user = self.create_user(
            "restricted@example.com"
        )

        restricted_membership = self.create_membership(
            restricted_user,
            self.company,
        )

        self.assign_role(
            restricted_membership,
            restricted_role,
        )

        self.authenticate_as(restricted_user)

        response = self.client.get(
            self.member_detail_url(self.target_membership),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ---------------------------------------------------------
    # COMPANY CONTEXT / EFFECTIVE PERMISSION TESTS
    # ---------------------------------------------------------

    def test_company_context_returns_company_membership_and_permissions(self):
        self.authenticate_as(self.member_user)

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["company"],
            {
                "id": self.company.pk,
                "name": self.company.name,
            },
        )

        self.assertEqual(
            response.data["membership"]["id"],
            self.target_membership.pk,
        )

        self.assertEqual(
            set(response.data["permissions"]),
            {"users.view"},
        )

    def test_company_context_combines_permissions_from_multiple_roles(self):
        self.assign_role(
            self.target_membership,
            self.extra_role,
        )

        self.assign_permissions(
            self.extra_role,
            ["users.update"],
        )

        self.authenticate_as(self.member_user)

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )
    
        self.assertEqual(
            set(response.data["permissions"]),
            {"users.view", "users.update"},
        )

    def test_company_context_excludes_inactive_permissions(self):
        inactive_permission = Permission.objects.create(
            codename="users.delete",
            name="Delete Users",
            module_key="core",
            source=Permission.Source.CORE,
            is_active=False,
        )

        RolePermission.objects.create(
            role=self.employee_role,
            permission=inactive_permission,
        )

        self.authenticate_as(self.member_user)

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            set(response.data["permissions"]),
            {"users.view"},
        )

        self.assertNotIn(
            "users.delete",
            response.data["permissions"],
        )
# ---------------------------------------------------------
# ACTIVE COMPANY SECURITY TESTS
# ---------------------------------------------------------

    def test_company_context_requires_authentication(self):
        self.client.force_authenticate(user=None)
        self.client.credentials()

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_select_company_returns_token_scoped_to_selected_company(self):
        refresh = RefreshToken.for_user(self.member_user)
        self.client.cookies[settings.REFRESH_COOKIE_NAME] = str(refresh)
        self.client.force_authenticate(user=self.member_user)

        response = self.client.post(
            self.select_company_url(),
            {"company_id": self.company.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            AccessToken(response.data["access"])["company_id"],
            self.company.pk,
        )

    def test_refresh_with_selected_company_returns_company_scoped_token(self):
        refresh = RefreshToken.for_user(self.member_user)
        self.client.cookies[settings.REFRESH_COOKIE_NAME] = str(refresh)

        response = self.client.post(
            self.refresh_token_url(),
            {"company_id": self.company.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            AccessToken(response.data["access"])["company_id"],
            self.company.pk,
        )


    def test_company_context_requires_company_id_in_token(self):
        refresh = RefreshToken.for_user(self.member_user)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}"
        )

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )


    def test_company_context_rejects_suspended_membership(self):
        self.target_membership.status = CompanyMembership.Status.SUSPENDED
        self.target_membership.save(update_fields=["status"])

        self.authenticate_as(self.member_user)

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )


    def test_company_context_rejects_another_company_without_membership(self):
        refresh = RefreshToken.for_user(self.member_user)
        refresh["company_id"] = self.other_company.pk

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}"
        )

        response = self.client.get(self.company_context_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
