
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.billing.models import CompanyModuleSubscription
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.company_modules.services.lifecycle import (
    ModuleNotAvailableError,
    install_company_module,
)
from apps.memberships.models import CompanyMembership
from apps.plugin_manager.models import ModuleCatalog


class PluginAccessSecurityTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
        )

        self.company_a = self.create_company(
            "Company A",
            "company-a@example.com",
        )

        self.company_b = self.create_company(
            "Company B",
            "company-b@example.com",
        )

        # Create plugin catalog entries in the test database.
        # HRMS is free by default in basic installation tests.
        # Paid subscription tests explicitly enable subscription requirements.
        self.hrms_catalog = ModuleCatalog.objects.create(
            key="hrms",
            name="HRMS",
            description="Human Resource Management System",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=False,
        )

        self.project_management_catalog = ModuleCatalog.objects.create(
            key="project_management",
            name="Project Management",
            description="Project Management module",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=False,
        )

        # The same user belongs to both companies.
        for company in (self.company_a, self.company_b):
            CompanyMembership.objects.create(
                user=self.user,
                company=company,
                role=CompanyMembership.Role.OWNER,
                status=CompanyMembership.Status.ACTIVE,
            )

    def create_company(self, name, email):
        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=email,
            phone="+911234567890",
            address_line_1="Test Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def authenticate_for_company(self, company):
        self.client.force_authenticate(
            user=self.user,
            token={"company_id": company.id},
        )

    def install_module(self, company, module_key):
        """
        Create an installed and enabled module.

        This represents a successfully installed module
        that is available to the company.
        """
        return CompanyModule.objects.create(
            company=company,
            module_key=module_key,
            entitlement_type=(
                CompanyModule.EntitlementType.PAID
                if ModuleCatalog.objects.get(key=module_key).requires_subscription
                else CompanyModule.EntitlementType.FREE
            ),
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
            installed_by=self.user,
        )

    def get_hrms_catalog(self):
        return self.hrms_catalog

    def create_hrms_subscription(
        self,
        company,
        status=CompanyModuleSubscription.Status.ACTIVE,
        starts_at=None,
        expires_at=None,
    ):
        now = timezone.now()

        subscription = CompanyModuleSubscription.objects.create(
            company=company,
            module=self.get_hrms_catalog(),
            billing_cycle=CompanyModuleSubscription.BillingCycle.MONTHLY,
            price_amount="999.00",
            currency="INR",
            status=status,
            starts_at=(
                starts_at
                if starts_at is not None
                else now - timedelta(minutes=5)
            ),
            expires_at=(
                expires_at
                if expires_at is not None
                else now + timedelta(days=30)
            ),
            created_by=self.user,
        )
        # Paid installations reference their specific subscription entitlement.
        CompanyModule.objects.filter(
            company=company, module_key="hrms",
            entitlement_type=CompanyModule.EntitlementType.PAID,
        ).update(entitlement_subscription_id=subscription.id)
        return subscription

    def install_via_service(self, company, module_key="hrms"):
        return install_company_module(
            company=company,
            user=self.user,
            module_key=module_key,
        )

    # ---------------------------------------------------------
    # Authentication and company context
    # ---------------------------------------------------------

    def test_unauthenticated_user_cannot_access_hrms(self):
        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 401)

    def test_user_without_company_context_cannot_access_hrms(self):
        self.client.force_authenticate(
            user=self.user,
            token={},
        )

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    # ---------------------------------------------------------
    # HRMS installation and enablement
    # ---------------------------------------------------------

    def test_uninstalled_hrms_returns_403(self):
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    def test_installed_hrms_returns_200(self):
        self.install_module(self.company_a, "hrms")
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["module"], "HRMS")
        self.assertEqual(
            response.data["company"]["id"],
            self.company_a.id,
        )

    def test_disabled_hrms_returns_403(self):
        module = self.install_module(
            self.company_a,
            "hrms",
        )

        self.authenticate_for_company(self.company_a)

        # Initially accessible.
        first_response = self.client.get("/api/plugins/hrms/")
        self.assertEqual(first_response.status_code, 200)

        # Disable without uninstalling.
        module.is_enabled = False
        module.save(
            update_fields=["is_enabled", "updated_at"],
        )

        # Access must now be blocked.
        second_response = self.client.get("/api/plugins/hrms/")
        self.assertEqual(second_response.status_code, 403)

        # Installation must remain intact.
        module.refresh_from_db()

        self.assertEqual(
            module.status,
            CompanyModule.Status.INSTALLED,
        )
        self.assertFalse(module.is_enabled)

    def test_uninstalling_module_immediately_blocks_access(self):
        module = self.install_module(
            self.company_a,
            "hrms",
        )

        self.authenticate_for_company(self.company_a)

        # Initially accessible.
        first_response = self.client.get("/api/plugins/hrms/")
        self.assertEqual(first_response.status_code, 200)

        # Uninstall the module.
        module.status = CompanyModule.Status.UNINSTALLED
        module.is_enabled = False

        module.save(
            update_fields=[
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        # Access should now be blocked.
        second_response = self.client.get("/api/plugins/hrms/")
        self.assertEqual(second_response.status_code, 403)

        # Verify both states.
        module.refresh_from_db()

        self.assertEqual(
            module.status,
            CompanyModule.Status.UNINSTALLED,
        )
        self.assertFalse(module.is_enabled)

    # ---------------------------------------------------------
    # Project Management installation
    # ---------------------------------------------------------

    def test_uninstalled_project_management_returns_403(self):
        self.authenticate_for_company(self.company_a)

        response = self.client.get(
            "/api/plugins/project-management/"
        )

        self.assertEqual(response.status_code, 403)

    def test_installed_project_management_returns_200(self):
        self.install_module(
            self.company_a,
            "project_management",
        )
        self.authenticate_for_company(self.company_a)

        response = self.client.get(
            "/api/plugins/project-management/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["module"],
            "Project Management",
        )

    # ---------------------------------------------------------
    # Company isolation
    # ---------------------------------------------------------

    def test_company_cannot_access_another_company_installed_module(self):
        # HRMS is installed only for Company B.
        self.install_module(self.company_b, "hrms")

        # The user selects Company A.
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    # ---------------------------------------------------------
    # Paid module subscription enforcement
    # ---------------------------------------------------------

    def test_available_paid_module_without_subscription_cannot_install(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])

        with self.assertRaises(ValidationError):
            self.install_via_service(self.company_a)

        self.assertFalse(
            CompanyModule.objects.filter(
                company=self.company_a,
                module_key="hrms",
            ).exists()
        )

    def test_available_paid_module_with_pending_subscription_cannot_install(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        self.create_hrms_subscription(
            self.company_a,
            status=CompanyModuleSubscription.Status.PENDING,
        )

        with self.assertRaises(ValidationError):
            self.install_via_service(self.company_a)

    def test_available_paid_module_with_active_subscription_can_install(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        self.create_hrms_subscription(self.company_a)

        module = self.install_via_service(self.company_a)

        self.assertEqual(module.status, CompanyModule.Status.INSTALLED)
        self.assertTrue(module.is_enabled)

    def test_available_free_module_without_subscription_can_install(self):
        module = self.install_via_service(
            self.company_a,
            module_key="project_management",
        )

        self.assertEqual(module.status, CompanyModule.Status.INSTALLED)
        self.assertTrue(module.is_enabled)

    def test_disabled_module_cannot_install(self):
        self.hrms_catalog.status = ModuleCatalog.Status.DISABLED
        self.hrms_catalog.save(update_fields=["status"])

        with self.assertRaises(ModuleNotAvailableError):
            self.install_via_service(self.company_a)

    def test_unregistered_module_cannot_install(self):
        ModuleCatalog.objects.create(
            key="unregistered",
            name="Unregistered",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=False,
        )

        with self.assertRaises(ModuleNotAvailableError):
            self.install_via_service(
                self.company_a,
                module_key="unregistered",
            )

    def test_cross_company_subscription_does_not_allow_installation(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        self.create_hrms_subscription(self.company_b)

        with self.assertRaises(ValidationError):
            self.install_via_service(self.company_a)

    def test_paid_hrms_without_subscription_returns_403(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(
            update_fields=["requires_subscription"],
        )

        self.install_module(self.company_a, "hrms")
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    def test_paid_hrms_with_active_subscription_returns_200(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(
            update_fields=["requires_subscription"],
        )

        self.install_module(self.company_a, "hrms")
        self.create_hrms_subscription(self.company_a)
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 200)

    def test_paid_hrms_with_pending_subscription_returns_403(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(
            update_fields=["requires_subscription"],
        )

        self.install_module(self.company_a, "hrms")

        self.create_hrms_subscription(
            self.company_a,
            status=CompanyModuleSubscription.Status.PENDING,
        )

        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    def test_paid_hrms_with_expired_subscription_returns_403(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(
            update_fields=["requires_subscription"],
        )

        self.install_module(self.company_a, "hrms")

        now = timezone.now()

        self.create_hrms_subscription(
            self.company_a,
            starts_at=now - timedelta(days=60),
            expires_at=now - timedelta(days=1),
        )

        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    def test_another_company_subscription_does_not_grant_access(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(
            update_fields=["requires_subscription"],
        )

        self.install_module(self.company_a, "hrms")

        # Subscription belongs to Company B, not Company A.
        self.create_hrms_subscription(self.company_b)

        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)

    # ---------------------------------------------------------
    # Global module availability
    # ---------------------------------------------------------

    def test_paid_installation_cannot_use_another_company_subscription(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        installation = self.install_module(self.company_a, "hrms")
        subscription = self.create_hrms_subscription(self.company_b)
        installation.entitlement_subscription_id = subscription.id
        installation.save(update_fields=["entitlement_subscription_id"])
        self.authenticate_for_company(self.company_a)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)

    def test_expired_paid_installation_stays_blocked_when_catalog_becomes_free(self):
        self.hrms_catalog.requires_subscription = True
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        self.install_module(self.company_a, "hrms")
        self.create_hrms_subscription(
            self.company_a,
            starts_at=timezone.now() - timedelta(days=60),
            expires_at=timezone.now() - timedelta(days=1),
        )
        self.hrms_catalog.requires_subscription = False
        self.hrms_catalog.save(update_fields=["requires_subscription"])
        self.authenticate_for_company(self.company_a)
        response = self.client.get("/api/plugins/hrms/dashboard/")
        self.assertEqual(response.status_code, 403)

    def test_maintenance_module_blocks_access(self):
        self.hrms_catalog.status = ModuleCatalog.Status.MAINTENANCE
        self.hrms_catalog.save(
            update_fields=["status"],
        )

        self.install_module(self.company_a, "hrms")
        self.authenticate_for_company(self.company_a)

        response = self.client.get("/api/plugins/hrms/")

        self.assertEqual(response.status_code, 403)
