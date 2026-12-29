from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.billing.models import CompanyModuleSubscription, ModuleSubscriptionPrice
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.plugin_manager.models import ModuleCatalog


class CheckoutValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Billing access is permission-based: the owner bypass needs the billing rows.
        call_command("seed_core_permissions", verbosity=0)
        cls.user = User.objects.create_user(email="checkout-owner@example.com")
        cls.company = Company.objects.create(
            name="Checkout Company",
            business_email="checkout-company@example.com",
            status=Company.Status.ACTIVE,
        )
        cls.membership = CompanyMembership.objects.create(
            user=cls.user,
            company=cls.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )
        cls.module = ModuleCatalog.objects.create(
            key="hrms",
            name="HRMS",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=True,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user, token={"company_id": self.company.pk})

    def assert_checkout_error(self, expected_body, cycle="monthly"):
        response = self.client.post(
            "/api/billing/subscriptions/",
            {"module_key": self.module.key, "billing_cycle": cycle},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), expected_body)
        self.assertFalse(CompanyModuleSubscription.objects.exists())

    def test_rejects_free_module(self):
        self.module.requires_subscription = False
        self.module.save(update_fields=["requires_subscription"])

        self.assert_checkout_error({
            "module_key": "This module is free and does not require a subscription.",
        })

    def test_rejects_unavailable_module(self):
        self.module.status = ModuleCatalog.Status.COMING_SOON
        self.module.save(update_fields=["status"])

        self.assert_checkout_error({"module_key": "This module is unavailable."})

    def test_rejects_missing_price(self):
        self.assert_checkout_error({
            "detail": "Subscription pricing has not been configured for this module.",
        })

    def test_rejects_zero_price_for_selected_cycle(self):
        for cycle, prices in (
            ("monthly", {"monthly_price": Decimal("0.00"), "yearly_price": Decimal("99.00")}),
            ("yearly", {"monthly_price": Decimal("9.00"), "yearly_price": Decimal("0.00")}),
        ):
            with self.subTest(cycle=cycle):
                ModuleSubscriptionPrice.objects.update_or_create(module=self.module, defaults=prices)
                self.assert_checkout_error({
                    "billing_cycle": f"The {cycle} price for this module must be greater than zero.",
                }, cycle=cycle)

    def test_member_is_denied_before_checkout_validation(self):
        self.membership.role = CompanyMembership.Role.MEMBER
        self.membership.save(update_fields=["role"])

        response = self.client.post("/api/billing/subscriptions/", {}, format="json")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"detail": "You do not have permission to create subscriptions."})
        self.assertFalse(CompanyModuleSubscription.objects.exists())
