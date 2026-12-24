
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership

from apps.platform_admin.permissions import PLATFORM_ADMIN_GROUP


class PlatformAdminPermissionTests(APITestCase):

    def setUp(self):
        self.url = reverse("platform_admin:access")

        self.platform_admin_group, _ = Group.objects.get_or_create(
            name=PLATFORM_ADMIN_GROUP
        )

        self.platform_admin = User.objects.create_user(
            email="platform@example.com",
            password="TestPassword123!",
            is_active=True,
            email_verified_at=timezone.now(),
        )

        self.platform_admin.groups.add(
            self.platform_admin_group
        )

        self.regular_user = User.objects.create_user(
            email="regular@example.com",
            password="TestPassword123!",
            is_active=True,
            email_verified_at=timezone.now(),
        )

        self.company = Company.objects.create(
            name="Test Company",
            industry="Technology",
            business_email="company@example.com",
            phone="1234567890",
            address_line_1="123 Main Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

        self.company_owner = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
            is_active=True,
            email_verified_at=timezone.now(),
        )

        CompanyMembership.objects.create(
            user=self.company_owner,
            company=self.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )

    def test_anonymous_user_cannot_check_platform_admin_access(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_platform_admin_receives_access_true(self):
        self.client.force_authenticate(
            user=self.platform_admin
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertTrue(
            response.data["is_platform_admin"]
        )

    def test_regular_user_receives_access_false(self):
        self.client.force_authenticate(
            user=self.regular_user
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            response.data["is_platform_admin"]
        )

    def test_company_owner_is_not_platform_admin(self):
        self.client.force_authenticate(
            user=self.company_owner
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            response.data["is_platform_admin"]
        )

    def test_company_roles_cannot_use_platform_lifecycle_actions(self):
        membership = CompanyMembership.objects.get(company=self.company, user=self.company_owner)
        url = reverse(
            "platform_admin:company-status",
            kwargs={"pk": self.company.pk, "action": "suspend"},
        )
        self.client.force_authenticate(
            user=self.company_owner, token={"company_id": self.company.pk},
        )

        for role in CompanyMembership.Role.values:
            with self.subTest(role=role):
                membership.role = role
                membership.save(update_fields=["role"])
                response = self.client.post(url)
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.company.refresh_from_db()
        self.assertEqual(self.company.status, Company.Status.ACTIVE)

    def test_platform_overview_requires_superuser_to_be_active(self):
        user = self.regular_user
        user.is_superuser = True
        user.save(update_fields=["is_superuser"])
        self.client.force_authenticate(user=user)
        url = reverse("platform_admin:overview")

        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

        user.is_active = False
        user.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)
