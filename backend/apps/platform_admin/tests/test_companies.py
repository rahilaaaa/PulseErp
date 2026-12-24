from unittest.mock import patch

from django.contrib.auth.models import Group
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.notifications import core_events
from apps.notifications.models import Notification
from apps.platform_admin.permissions import PLATFORM_ADMIN_GROUP


class PlatformAdminCompanyTests(APITestCase):
    def setUp(self):
        group, _ = Group.objects.get_or_create(
            name=PLATFORM_ADMIN_GROUP
        )

        self.admin = User.objects.create_user(
            email="companies-admin@example.com",
            password="TestPassword123!",
            is_active=True,
        )
        self.admin.groups.add(group)
        self.client.force_authenticate(user=self.admin)

        self.company = self.create_company(
            name="Nimbus Technologies",
            email="nimbus@example.com",
            industry="Technology",
            status_value=Company.Status.ACTIVE,
        )

        self.second_company = self.create_company(
            name="Lotus Retail",
            email="lotus@example.com",
            industry="Retail",
            status_value=Company.Status.PENDING,
        )

        self.list_url = reverse("platform_admin:companies")

    def create_company(
        self,
        name,
        email,
        industry,
        status_value,
    ):
        return Company.objects.create(
            name=name,
            industry=industry,
            business_email=email,
            phone="1234567890",
            address_line_1="123 Main Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=status_value,
        )

    def test_company_list_returns_paginated_results(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 2)

    def test_company_search_matches_name(self):
        response = self.client.get(
            self.list_url,
            {"search": "Nimbus"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["name"],
            "Nimbus Technologies",
        )

    def test_company_search_matches_business_email(self):
        response = self.client.get(
            self.list_url,
            {"search": "lotus@example.com"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_company_status_filter(self):
        response = self.client.get(
            self.list_url,
            {"status": Company.Status.ACTIVE},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["id"],
            self.company.id,
        )

    def test_invalid_company_status_returns_400(self):
        response = self.client.get(
            self.list_url,
            {"status": "invalid"},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_industry_filter(self):
        response = self.client.get(
            self.list_url,
            {"industry": "Technology"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    def test_pagination_page_size(self):
        response = self.client.get(
            self.list_url,
            {"page": 1, "page_size": 1},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertIsNotNone(response.data["next"])

    def test_company_detail_returns_company(self):
        url = reverse(
            "platform_admin:company-detail",
            kwargs={"pk": self.company.pk},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Nimbus Technologies")
        self.assertIn("active_memberships_count", response.data)
        self.assertIn("installed_modules_count", response.data)

    def test_company_detail_returns_404_for_unknown_company(self):
        url = reverse(
            "platform_admin:company-detail",
            kwargs={"pk": 999999},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_company_profile_can_be_updated(self):
        url = reverse(
            "platform_admin:company-detail",
            kwargs={"pk": self.company.pk},
        )

        response = self.client.patch(
            url,
            {"name": "Nimbus Technologies Updated"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.company.refresh_from_db()
        self.assertEqual(
            self.company.name,
            "Nimbus Technologies Updated",
        )

    def test_company_status_cannot_be_changed_through_profile_update(self):
        url = reverse(
            "platform_admin:company-detail",
            kwargs={"pk": self.company.pk},
        )

        response = self.client.patch(
            url,
            {"status": Company.Status.SUSPENDED},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.company.refresh_from_db()
        self.assertEqual(self.company.status, Company.Status.ACTIVE)

    def test_company_can_be_suspended(self):
        url = reverse(
            "platform_admin:company-status",
            kwargs={
                "pk": self.company.pk,
                "action": "suspend",
            },
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.company.refresh_from_db()
        self.assertEqual(self.company.status, Company.Status.SUSPENDED)

    def test_company_can_be_reactivated(self):
        self.company.status = Company.Status.SUSPENDED
        self.company.save(update_fields=["status"])

        url = reverse(
            "platform_admin:company-status",
            kwargs={
                "pk": self.company.pk,
                "action": "activate",
            },
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.company.refresh_from_db()
        self.assertEqual(self.company.status, Company.Status.ACTIVE)

    def test_already_suspended_company_cannot_be_suspended_again(self):
        self.company.status = Company.Status.SUSPENDED
        self.company.save(update_fields=["status"])

        url = reverse(
            "platform_admin:company-status",
            kwargs={
                "pk": self.company.pk,
                "action": "suspend",
            },
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_invalid_company_action_returns_400(self):
        url = reverse(
            "platform_admin:company-status",
            kwargs={
                "pk": self.company.pk,
                "action": "delete",
            },
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_already_active_company_cannot_be_activated_again(self):
        url = reverse(
            "platform_admin:company-status",
            kwargs={"pk": self.company.pk, "action": "activate"},
        )
        previous_update = self.company.updated_at

        with self.captureOnCommitCallbacks() as callbacks:
            response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {"detail": "Company is already active."})
        self.company.refresh_from_db()
        self.assertEqual(self.company.updated_at, previous_update)
        self.assertEqual(callbacks, [])

    def test_status_change_rolls_back_with_its_notification(self):
        owner = User.objects.create_user(email="lifecycle-owner@example.com")
        CompanyMembership.objects.create(
            company=self.company,
            user=owner,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )
        url = reverse(
            "platform_admin:company-status",
            kwargs={"pk": self.company.pk, "action": "suspend"},
        )
        previous_update = self.company.updated_at
        original_event = core_events.company_status_changed
        notifications = Notification.objects.filter(
            event_type="company.status_changed", company=self.company, recipient=owner,
        )

        def notify_then_fail(company, *, actor):
            self.assertEqual(
                Company.objects.get(pk=company.pk).status, Company.Status.SUSPENDED,
            )
            original_event(company, actor=actor)
            self.assertTrue(notifications.exists())
            raise RuntimeError("Simulated failure after recording notification")

        with patch.object(core_events, "company_status_changed", side_effect=notify_then_fail):
            with self.captureOnCommitCallbacks() as callbacks:
                with self.assertRaisesRegex(RuntimeError, "Simulated failure"):
                    self.client.post(url)

        self.company.refresh_from_db()
        self.assertEqual(self.company.status, Company.Status.ACTIVE)
        self.assertEqual(self.company.updated_at, previous_update)
        self.assertFalse(notifications.exists())
        self.assertEqual(callbacks, [])
