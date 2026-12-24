"""Characterization tests for company onboarding setup.

These tests record the current behaviour of
POST /api/companies/onboarding/setup/ so that moving its business
logic out of the view cannot change responses, data or roles.
"""

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole


SETUP_URL = "/api/companies/onboarding/setup/"


def valid_payload(**overrides):
    payload = {
        "name": "  Acme Pvt Ltd  ",
        "industry": "Manufacturing",
        "company_size": "11-50",
        "phone": "98765 43210",
        "address_line_1": "12 Industrial Road",
        "city": "Kannur",
        "state": "Kerala",
        "postal_code": "670001",
    }
    payload.update(overrides)
    return payload


class CompanyOnboardingSetupTests(APITestCase):
    def setUp(self):
        # Provisioning requires the core permission catalog, as in deployment.
        call_command("seed_core_permissions", verbosity=0)

        self.user = User.objects.create_user(
            email="Founder@Example.com",
            password="TestPassword123!",
        )
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=["email_verified_at"])

        self.client.force_authenticate(user=self.user)

    def test_verified_user_creates_company_with_owner_membership(self):
        response = self.client.post(SETUP_URL, valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["message"], "Company created successfully.")

        company = Company.objects.get()
        self.assertEqual(company.name, "Acme Pvt Ltd")
        self.assertEqual(company.industry, "Manufacturing")
        self.assertEqual(company.phone, "+919876543210")
        self.assertEqual(company.business_email, "founder@example.com")
        self.assertEqual(company.status, Company.Status.ACTIVE)
        self.assertFalse(company.onboarding_completed)
        self.assertEqual(company.country, "India")

        self.assertEqual(response.data["company"]["id"], company.pk)

        membership = CompanyMembership.objects.get(user=self.user, company=company)
        self.assertEqual(membership.role, CompanyMembership.Role.OWNER)
        self.assertEqual(membership.status, CompanyMembership.Status.ACTIVE)
        self.assertIsNotNone(membership.joined_at)
        self.assertEqual(
            response.data["membership"],
            {
                "id": membership.pk,
                "role": CompanyMembership.Role.OWNER,
                "status": CompanyMembership.Status.ACTIVE,
            },
        )

    def test_setup_provisions_protected_company_admin_role_for_owner(self):
        self.client.post(SETUP_URL, valid_payload(), format="json")

        company = Company.objects.get()
        admin_role = CompanyRole.objects.get(company=company, slug="company-admin")
        self.assertTrue(admin_role.is_system)
        self.assertTrue(admin_role.is_protected)

        membership = CompanyMembership.objects.get(user=self.user, company=company)
        self.assertTrue(
            MembershipRole.objects.filter(membership=membership, role=admin_role).exists()
        )

    def test_second_setup_for_same_user_returns_conflict_and_creates_nothing(self):
        self.client.post(SETUP_URL, valid_payload(), format="json")
        roles_before = CompanyRole.objects.count()

        response = self.client.post(
            SETUP_URL,
            valid_payload(name="Second Co"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            response.data,
            {"detail": "You already have a company membership."},
        )
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(CompanyRole.objects.count(), roles_before)

    def test_unverified_user_is_rejected_and_nothing_is_created(self):
        self.user.email_verified_at = None
        self.user.save(update_fields=["email_verified_at"])

        response = self.client.post(SETUP_URL, valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data,
            {"detail": "Please verify your email before setting up a company."},
        )
        self.assertFalse(Company.objects.exists())
        self.assertFalse(CompanyMembership.objects.exists())

    def test_invalid_phone_is_rejected_and_nothing_is_created(self):
        response = self.client.post(
            SETUP_URL,
            valid_payload(phone="12345"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data)
        self.assertFalse(Company.objects.exists())
        self.assertFalse(CompanyMembership.objects.exists())

    def test_unknown_company_size_is_rejected(self):
        response = self.client.post(
            SETUP_URL,
            valid_payload(company_size="2-3"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("company_size", response.data)
        self.assertFalse(Company.objects.exists())

    def test_unauthenticated_request_is_rejected(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(SETUP_URL, valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Company.objects.exists())

    def test_setup_rolls_back_when_role_provisioning_fails(self):
        Permission.objects.filter(
            codename="roles.permissions.view",
            source=Permission.Source.CORE,
        ).update(is_active=False)

        with self.assertRaisesMessage(
            ValidationError,
            "Required active core permissions are missing: roles.permissions.view.",
        ):
            self.client.post(SETUP_URL, valid_payload(), format="json")

        self.assertFalse(Company.objects.exists())
        self.assertFalse(CompanyMembership.objects.exists())
        self.assertFalse(CompanyRole.objects.exists())
