
from django.contrib.auth.models import Group
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership
from apps.platform_admin.permissions import PLATFORM_ADMIN_GROUP


class PlatformAdminOverviewTests(APITestCase):
    def setUp(self):
        group, _ = Group.objects.get_or_create(
            name=PLATFORM_ADMIN_GROUP
        )

        self.admin = User.objects.create_user(
            email="overview-admin@example.com",
            password="TestPassword123!",
            is_active=True,
        )
        self.admin.groups.add(group)

        self.owner = User.objects.create_user(
            email="overview-owner@example.com",
            password="TestPassword123!",
            is_active=True,
        )

        self.company = Company.objects.create(
            name="Overview Company",
            industry="Technology",
            business_email="overview-company@example.com",
            phone="1234567890",
            address_line_1="123 Main Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

        CompanyMembership.objects.create(
            user=self.owner,
            company=self.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )

        CompanyModule.objects.create(
            company=self.company,
            module_key="hrms",
            status=CompanyModule.Status.INSTALLED,
        )

        self.client.force_authenticate(user=self.admin)
        self.url = reverse("platform_admin:overview")

    def test_overview_returns_correct_database_counts(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "companies": {
                    "total": 1,
                    "active": 1,
                    "pending": 0,
                    "suspended": 0,
                },
                "users": {
                    "total": 2,
                    "active": 2,
                },
                "active_memberships": 1,
                "installed_modules": 1,
            },
        )

    def test_overview_counts_company_statuses_separately(self):
        Company.objects.create(
            name="Pending Company",
            industry="Retail",
            business_email="pending@example.com",
            phone="1234567891",
            address_line_1="456 Main Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.PENDING,
        )

        Company.objects.create(
            name="Suspended Company",
            industry="Manufacturing",
            business_email="suspended@example.com",
            phone="1234567892",
            address_line_1="789 Main Street",
            city="Kozhikode",
            state="Kerala",
            postal_code="673001",
            country="India",
            status=Company.Status.SUSPENDED,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["companies"], {
            "total": 3,
            "active": 1,
            "pending": 1,
            "suspended": 1,
        })
