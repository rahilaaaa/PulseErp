
from django.test import TestCase

from apps.accounts.models import User
from apps.authorization.access import (
    get_company_permissions,
    has_company_permission,
)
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


class CompanyPermissionAccessTests(TestCase):

    def test_owner_gets_new_active_company_permissions_without_role_assignment(self):
        self.membership.role = CompanyMembership.Role.OWNER
        self.membership.save(update_fields=["role"])
        self.create_permission("hrms.employee.view")
        self.create_permission("hrms.payroll.view", is_active=False)
        self.create_permission("platform.modules.manage")
        permissions = get_company_permissions(user=self.user, company=self.company)
        self.assertIn("hrms.employee.view", permissions)
        self.assertNotIn("hrms.payroll.view", permissions)
        self.assertNotIn("platform.modules.manage", permissions)
        self.create_permission("hrms.leave.view")
        self.assertTrue(has_company_permission(user=self.user, company=self.company, permission="hrms.leave.view"))
        self.assertEqual(get_company_permissions(user=self.user, company=self.other_company), set())
        self.membership.status = CompanyMembership.Status.SUSPENDED
        self.membership.save(update_fields=["status"])
        self.assertEqual(get_company_permissions(user=self.user, company=self.company), set())

    def setUp(self):
        self.user = User.objects.create_user(
            email="employee@example.com",
            password="TestPassword123!",
        )

        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        self.membership = self.create_membership(
            self.user,
            self.company,
        )

        self.other_membership = self.create_membership(
            self.user,
            self.other_company,
        )

        self.role = self.create_role(
            self.company,
            "Employee",
            "employee",
        )

        self.other_role = self.create_role(
            self.other_company,
            "Other Employee",
            "other-employee",
        )

    def create_company(self, name):
        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=f"{name.lower().replace(' ', '')}@example.com",
            phone="1234567890",
            address_line_1="123 Test Street",
            address_line_2="",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def create_membership(self, user, company, status=None):
        return CompanyMembership.objects.create(
            user=user,
            company=company,
            status=status or CompanyMembership.Status.ACTIVE,
        )

    def create_role(self, company, name, slug):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
        )

    def create_permission(self, codename, is_active=True):
        return Permission.objects.create(
            codename=codename,
            name=codename.replace(".", " ").title(),
            module_key="core",
            source=Permission.Source.CORE,
            is_active=is_active,
        )

    def assign_role(self, membership, role):
        return MembershipRole.objects.create(
            membership=membership,
            role=role,
        )

    def assign_permission(self, role, permission):
        return RolePermission.objects.create(
            role=role,
            permission=permission,
        )

    def test_user_gets_permission_from_assigned_role(self):
        permission = self.create_permission("users.view")

        self.assign_role(self.membership, self.role)
        self.assign_permission(self.role, permission)

        self.assertTrue(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="users.view",
            )
        )

    def test_permissions_are_combined_across_multiple_roles(self):
        first_permission = self.create_permission("hrms.employees.view")
        second_permission = self.create_permission("hrms.payroll.view")

        second_role = self.create_role(
            self.company,
            "Payroll Manager",
            "payroll-manager",
        )

        self.assign_role(self.membership, self.role)
        self.assign_role(self.membership, second_role)

        self.assign_permission(self.role, first_permission)
        self.assign_permission(second_role, second_permission)

        permissions = get_company_permissions(
            user=self.user,
            company=self.company,
        )

        self.assertEqual(
            permissions,
            {
                "hrms.employees.view",
                "hrms.payroll.view",
            },
        )

    def test_permissions_are_isolated_between_companies(self):
        permission = self.create_permission("company.settings.update")

        self.assign_role(self.other_membership, self.other_role)
        self.assign_permission(self.other_role, permission)

        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="company.settings.update",
            )
        )

        self.assertTrue(
            has_company_permission(
                user=self.user,
                company=self.other_company,
                permission="company.settings.update",
            )
        )

    def test_cross_company_role_assignment_is_ignored(self):
        permission = self.create_permission("company.settings.update")

        # Deliberately create an invalid cross-company assignment.
        MembershipRole.objects.create(
            membership=self.membership,
            role=self.other_role,
        )

        self.assign_permission(self.other_role, permission)

        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="company.settings.update",
            )
        )

    def test_inactive_membership_gets_no_permissions(self):
        permission = self.create_permission("users.view")

        self.assign_role(self.membership, self.role)
        self.assign_permission(self.role, permission)

        self.membership.status = CompanyMembership.Status.SUSPENDED
        self.membership.save(update_fields=["status"])

        self.assertEqual(
            get_company_permissions(
                user=self.user,
                company=self.company,
            ),
            set(),
        )

    def test_inactive_permission_is_ignored(self):
        permission = self.create_permission(
            "users.view",
            is_active=False,
        )

        self.assign_role(self.membership, self.role)
        self.assign_permission(self.role, permission)

        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="users.view",
            )
        )

    def test_unassigned_permission_is_denied(self):
        self.assign_role(self.membership, self.role)

        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="users.view",
            )
        )

    def test_membership_without_roles_gets_no_permissions(self):
        permission = self.create_permission("users.view")

        self.assign_permission(self.role, permission)

        self.assertEqual(
            get_company_permissions(
                user=self.user,
                company=self.company,
            ),
            set(),
        )

    def test_invalid_permission_input_is_denied(self):
        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission="",
            )
        )

        self.assertFalse(
            has_company_permission(
                user=self.user,
                company=self.company,
                permission=None,
            )
        )
