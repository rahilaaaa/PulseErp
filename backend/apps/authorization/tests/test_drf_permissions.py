
from types import SimpleNamespace

from django.test import TestCase

from apps.accounts.models import User
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)
from apps.authorization.permissions import HasCompanyPermission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole


class HasCompanyPermissionTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="permission@example.com",
            password="TestPassword123!",
        )

        self.company = Company.objects.create(
            name="Permission Test Company",
            industry="Technology",
            business_email="company@example.com",
            phone="1234567890",
            address_line_1="123 Test Street",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country="India",
            status=Company.Status.ACTIVE,
        )

        self.membership = CompanyMembership.objects.create(
            user=self.user,
            company=self.company,
            status=CompanyMembership.Status.ACTIVE,
        )

        self.role = CompanyRole.objects.create(
            company=self.company,
            name="Test Role",
            slug="test-role",
        )

        self.permission = Permission.objects.create(
            codename="users.invite",
            name="Invite Users",
            module_key="core",
            source=Permission.Source.CORE,
            is_active=True,
        )

        MembershipRole.objects.create(
            membership=self.membership,
            role=self.role,
        )

        RolePermission.objects.create(
            role=self.role,
            permission=self.permission,
        )

        self.permission_class = HasCompanyPermission()

        self.request = SimpleNamespace(
            user=self.user,
            company=self.company,
        )

        self.view = SimpleNamespace(
            required_permission="users.invite",
        )

    def test_allows_user_with_required_permission(self):
        self.assertTrue(
            self.permission_class.has_permission(
                self.request,
                self.view,
            )
        )

    def test_denies_user_without_required_permission(self):
        self.view.required_permission = "users.deactivate"

        self.assertFalse(
            self.permission_class.has_permission(
                self.request,
                self.view,
            )
        )

    def test_denies_when_company_context_is_missing(self):
        self.request.company = None

        self.assertFalse(
            self.permission_class.has_permission(
                self.request,
                self.view,
            )
        )

    def test_denies_when_required_permission_is_missing(self):
        del self.view.required_permission

        self.assertFalse(
            self.permission_class.has_permission(
                self.request,
                self.view,
            )
        )

    def test_denies_when_required_permission_is_empty(self):
        self.view.required_permission = ""

        self.assertFalse(
            self.permission_class.has_permission(
                self.request,
                self.view,
            )
        )
