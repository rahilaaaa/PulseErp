from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from apps.billing.models import CompanyModuleSubscription
from apps.billing.services.entitlements import ensure_module_entitlement
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.plugin_manager.models import ModuleCatalog


class CancelledSubscriptionEntitlementTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Entitlement Company",
            industry="Technology",
            business_email="entitlement-company@example.com",
            phone="+911234567890",
            address_line_1="Test Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.ACTIVE,
        )
        self.module = ModuleCatalog.objects.create(
            key="hrms",
            name="HRMS",
            description="Human Resource Management System",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=True,
        )
        self.subscription = CompanyModuleSubscription.objects.create(
            company=self.company,
            module=self.module,
            billing_cycle=CompanyModuleSubscription.BillingCycle.MONTHLY,
            price_amount=Decimal("499.00"),
            currency="INR",
            status=CompanyModuleSubscription.Status.CANCELLED,
            starts_at=timezone.now() - timedelta(days=1),
            expires_at=timezone.now() + timedelta(days=10),
        )
        self.installation = CompanyModule.objects.create(
            company=self.company,
            module_key=self.module.key,
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
            entitlement_type=CompanyModule.EntitlementType.PAID,
            entitlement_subscription_id=self.subscription.id,
            entitlement_expires_at=self.subscription.expires_at,
        )

    def test_cancelled_subscription_remains_valid_until_expiry(self):
        ensure_module_entitlement(
            self.company,
            self.module,
            installation=self.installation,
        )

