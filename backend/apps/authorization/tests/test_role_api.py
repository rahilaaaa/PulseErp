
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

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


class CompanyRoleAPITests(APITestCase):

    def setUp(self):
        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        self.admin_user = self.create_user("admin@example.com")
        self.member_user = self.create_user("member@example.com")

        self.admin_membership = self.create_membership(
            self.admin_user,
            self.company,
        )

        self.member_membership = self.create_membership(
            self.member_user,
            self.company,
        )

        self.admin_role = self.create_role(
            self.company,
            "Company Admin",
            "company-admin",
            is_system=True,
            is_protected=True,
        )

        self.member_role = self.create_role(
            self.company,
            "Employee",
            "employee"
        )

        self.other_company_role = self.create_role(
            self.other_company,
            "Other Company Role",
            "other-company-role",
        )

        self.assign_role(
            self.admin_membership,
            self.admin_role,
        )

        self.assign_role(
            self.member_membership,
            self.member_role,
        )

        self.roles_view_permission = self.create_permission(
            "roles.view",
        )

        self.roles_create_permission = self.create_permission(
            "roles.create",
        )

        self.roles_update_permission = self.create_permission(
            "roles.update",
        )

        self.roles_delete_permission = self.create_permission(
            "roles.delete",
        )
        self.roles_permissions_view_permission = self.create_permission(
            "roles.permissions.view",
        )
        self.roles_permissions_update_permission = self.create_permission(
            "roles.permissions.update",
        )

        self.assign_permissions(
            self.admin_role,
            [
                self.roles_view_permission,
                self.roles_create_permission,
                self.roles_update_permission,
                self.roles_delete_permission,
                self.roles_permissions_view_permission,
                self.roles_permissions_update_permission,
            ],
        )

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
        is_system=False,
        is_protected=False,
    ):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
            is_system=is_system,
            is_protected=is_protected,
        )

    def create_permission(
        self,
        codename,
        module_key="core",
        is_active=True,
        source=Permission.Source.CORE,
    ):
        return Permission.objects.create(
            codename=codename,
            name=codename.replace(".", " ").title(),
            module_key=module_key,
            source=source,
            is_active=is_active,
        )

    def assign_role(self, membership, role):
        return MembershipRole.objects.create(
            membership=membership,
            role=role,
        )

    def assign_permissions(self, role, permissions):
        RolePermission.objects.bulk_create(
            [
                RolePermission(
                    role=role,
                    permission=permission,
                )
                for permission in permissions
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

    def roles_url(self):
        return "/api/authorization/roles/"

    def role_detail_url(self, role):
        return f"/api/authorization/roles/{role.pk}/"

    def permissions_url(self):
        return "/api/authorization/permissions/"

    def role_permissions_url(self, role):
        return f"/api/authorization/roles/{role.pk}/permissions/"

    # ---------------------------------------------------------
    # ROLE LIST TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_list_company_roles(self):
        self.authenticate_as(self.admin_user)

        response = self.client.get(self.roles_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        role_names = {
            role["name"]
            for role in response.data
        }

        self.assertIn("Company Admin", role_names)
        self.assertIn("Employee", role_names)
        self.assertNotIn("Basic Member", role_names)
        self.assertNotIn("Other Company Role", role_names)

    def test_user_without_roles_view_cannot_list_roles(self):
        self.authenticate_as(self.member_user)

        response = self.client.get(self.roles_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_user_without_roles_create_cannot_create_role(self):
        RolePermission.objects.create(
            role=self.member_role,
            permission=self.roles_view_permission,
        )

        self.authenticate_as(self.member_user)

        response = self.client.post(
            self.roles_url(),
            {
                "name": "HR Manager",
                "description": "Manages HR operations",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            CompanyRole.objects.filter(
                company=self.company,
                slug="hr-manager",
            ).exists()
        )

    def test_company_admin_can_create_custom_role(self):
        self.authenticate_as(self.admin_user)

        response = self.client.post(
            self.roles_url(),
            {
                "name": "HR Manager",
                "description": "Manages HR operations",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            CompanyRole.objects.filter(
                company=self.company,
                name="HR Manager",
                slug="hr-manager",
                is_system=False,
                is_protected=False,
            ).exists()
        )

    def test_user_cannot_access_roles_without_active_membership(self):
        self.admin_membership.status = (
            CompanyMembership.Status.SUSPENDED
        )
        self.admin_membership.save(update_fields=["status"])

        self.authenticate_as(self.admin_user)

        response = self.client.get(self.roles_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_unauthenticated_user_cannot_list_roles(self):
        response = self.client.get(self.roles_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ---------------------------------------------------------
    # ROLE DETAIL TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_retrieve_role(self):
        self.authenticate_as(self.admin_user)

        response = self.client.get(
            self.role_detail_url(self.member_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["name"],
            "Employee",
        )

    def test_user_cannot_retrieve_another_company_role(self):
        self.authenticate_as(self.admin_user)

        response = self.client.get(
            self.role_detail_url(self.other_company_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    # ---------------------------------------------------------
    # ROLE UPDATE TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_update_custom_role(self):
        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        self.authenticate_as(self.admin_user)

        response = self.client.patch(
            self.role_detail_url(custom_role),
            {
                "name": "Senior HR Manager",
                "description": "Manages HR operations",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        custom_role.refresh_from_db()

        self.assertEqual(
            custom_role.name,
            "Senior HR Manager",
        )

        self.assertEqual(
            custom_role.slug,
            "senior-hr-manager",
        )

        self.assertEqual(
            custom_role.description,
            "Manages HR operations",
        )

    def test_company_admin_cannot_update_protected_role(self):
        self.authenticate_as(self.admin_user)

        response = self.client.patch(
            self.role_detail_url(self.admin_role),
            {
                "name": "Modified Company Admin",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.admin_role.refresh_from_db()

        self.assertEqual(
            self.admin_role.name,
            "Company Admin",
        )

    def test_user_without_roles_update_cannot_update_role(self):
        RolePermission.objects.create(
            role=self.member_role,
            permission=self.roles_view_permission,
        )

        self.authenticate_as(self.member_user)

        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        response = self.client.patch(
            self.role_detail_url(custom_role),
            {
                "name": "Updated HR Manager",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # ---------------------------------------------------------
    # ROLE DELETE TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_delete_unused_custom_role(self):
        custom_role = self.create_role(
            self.company,
            "Temporary Role",
            "temporary-role",
        )

        self.authenticate_as(self.admin_user)

        response = self.client.delete(
            self.role_detail_url(custom_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            CompanyRole.objects.filter(
                pk=custom_role.pk,
            ).exists()
        )

    def test_company_admin_cannot_delete_protected_role(self):
        self.authenticate_as(self.admin_user)

        response = self.client.delete(
            self.role_detail_url(self.admin_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=self.admin_role.pk,
            ).exists()
        )

    def test_company_admin_cannot_delete_system_role(self):
        system_role = self.create_role(
            self.company,
            "System Role",
            "system-role",
            is_system=True,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.delete(
            self.role_detail_url(system_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=system_role.pk,
            ).exists()
        )

    def test_company_admin_cannot_delete_role_assigned_to_membership(self):
        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        self.assign_role(
            self.member_membership,
            custom_role,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.delete(
            self.role_detail_url(custom_role),
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertTrue(
            CompanyRole.objects.filter(
                pk=custom_role.pk,
            ).exists()
        )

    # ---------------------------------------------------------
    # PERMISSION CATALOG TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_list_active_permissions(self):
        active_permission = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        self.create_permission(
            "hr.inactive",
            module_key="hrms",
            is_active=False,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.get(self.permissions_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        codenames = {
            permission["codename"]
            for permission in response.data
        }

        self.assertIn(
            active_permission.codename,
            codenames,
        )

        self.assertNotIn(
            "hr.inactive",
            codenames,
        )

    def test_permission_catalog_can_filter_by_module(self):
        self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        self.create_permission(
            "project_management.projects.view_all",
            module_key="project_management",
            source=Permission.Source.PLUGIN,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            self.permissions_url(),
            {"module_key": "hrms"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        for permission in response.data:
            self.assertEqual(
                permission["module_key"],
                "hrms",
            )

    def test_permission_catalog_requires_dedicated_view_permission(self):
        RolePermission.objects.create(
            role=self.member_role,
            permission=self.roles_view_permission,
        )
        self.authenticate_as(self.member_user)

        response = self.client.get(self.permissions_url())

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_permission_catalog_returns_category_metadata(self):
        self.create_permission("company.settings.view")
        self.authenticate_as(self.admin_user)

        response = self.client.get(self.permissions_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        company_permission = next(
            item for item in response.data
            if item["codename"] == "company.settings.view"
        )
        self.assertEqual(company_permission["category"], "company")
        self.assertEqual(company_permission["category_label"], "Company")

    # ---------------------------------------------------------
    # ROLE PERMISSION REPLACEMENT TESTS
    # ---------------------------------------------------------

    def test_company_admin_can_replace_role_permissions(self):
        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        permission_one = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        permission_two = self.create_permission(
            "hr.update",
            module_key="hrms",
        )

        # An actor may grant only permissions it holds, so the admin role carries both.
        RolePermission.objects.create(role=self.admin_role, permission=permission_one)
        RolePermission.objects.create(role=self.admin_role, permission=permission_two)

        self.authenticate_as(self.admin_user)

        response = self.client.put(
            self.role_permissions_url(custom_role),
            {
                "permission_ids": [
                    permission_one.pk,
                    permission_two.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        assigned_ids = set(
            RolePermission.objects.filter(
                role=custom_role,
            ).values_list(
                "permission_id",
                flat=True,
            )
        )

        self.assertEqual(
            assigned_ids,
            {
                permission_one.pk,
                permission_two.pk,
            },
        )

    def test_company_admin_can_remove_all_role_permissions(self):
        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        permission = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        RolePermission.objects.create(
            role=custom_role,
            permission=permission,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.put(
            self.role_permissions_url(custom_role),
            {
                "permission_ids": [],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            RolePermission.objects.filter(
                role=custom_role,
            ).exists()
        )

    def test_cannot_assign_inactive_permission_to_role(self):
        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        inactive_permission = self.create_permission(
            "hr.inactive",
            module_key="hrms",
            is_active=False,
        )

        self.authenticate_as(self.admin_user)

        response = self.client.put(
            self.role_permissions_url(custom_role),
            {
                "permission_ids": [
                    inactive_permission.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertFalse(
            RolePermission.objects.filter(
                role=custom_role,
                permission=inactive_permission,
            ).exists()
        )

    def test_cannot_replace_permissions_of_protected_role(self):
        permission = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        self.authenticate_as(self.admin_user)

        response = self.client.put(
            self.role_permissions_url(self.admin_role),
            {
                "permission_ids": [
                    permission.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_user_without_roles_update_cannot_replace_permissions(self):
        RolePermission.objects.create(
            role=self.member_role,
            permission=self.roles_view_permission,
        )

        custom_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        permission = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        self.authenticate_as(self.member_user)

        response = self.client.put(
            self.role_permissions_url(custom_role),
            {
                "permission_ids": [
                    permission.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            RolePermission.objects.filter(
                role=custom_role,
                permission=permission,
            ).exists()
        )

    def test_cannot_replace_permissions_of_another_company_role(self):
        permission = self.create_permission(
            "hr.view",
            module_key="hrms",
        )

        self.authenticate_as(self.admin_user)

        response = self.client.put(
            self.role_permissions_url(self.other_company_role),
            {
                "permission_ids": [
                    permission.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
