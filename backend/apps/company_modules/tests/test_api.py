
from django.test import TestCase
from rest_framework.test import APIClient

from apps.plugin_manager.models import ModuleCatalog
from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.company_modules.models import CompanyModule
from apps.billing.models import ModuleSubscriptionPrice


class CompanyModuleAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
        )

        self.member = User.objects.create_user(
            email="member@example.com",
            password="TestPassword123!",
        )

        self.company = Company.objects.create(
            name="Test Company",
            industry="Technology",
            business_email="company@example.com",
            phone="+911234567890",
            address_line_1="Test Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.ACTIVE,
        )

        CompanyMembership.objects.create(
            user=self.owner,
            company=self.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )

        CompanyMembership.objects.create(
            user=self.member,
            company=self.company,
            role=CompanyMembership.Role.MEMBER,
            status=CompanyMembership.Status.ACTIVE,
        )

        for module_key, module_name in [
            ("hrms", "HRMS"),
            ("project_management", "Project Management"),
        ]:
            ModuleCatalog.objects.update_or_create(
                key=module_key,
                defaults={
                    "name": module_name,
                    "description": module_name,
                    "version": "1.0.0",
                    "status": ModuleCatalog.Status.AVAILABLE,
                    "is_registered": True,
                },
            )

    def authenticate_as(self, user):
        self.client.force_authenticate(
            user=user,
            token={"company_id": self.company.id},
        )

    def create_module(self, is_enabled=True):
        return CompanyModule.objects.create(
            company=self.company,
            module_key="hrms",
            status=CompanyModule.Status.INSTALLED,
            is_enabled=is_enabled,
            installed_by=self.owner,
        )

    def test_available_modules_requires_authentication(self):
        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_can_view_available_modules(self):
        self.authenticate_as(self.member)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 200)

        module_keys = {
            module["key"] for module in response.data
        }

        self.assertIn("hrms", module_keys)
        self.assertIn("project_management", module_keys)

    def test_available_modules_include_enablement_fields(self):
        self.create_module(is_enabled=False)
        self.authenticate_as(self.owner)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 200)

        hrms = next(
            module
            for module in response.data
            if module["key"] == "hrms"
        )

        self.assertEqual(
            hrms["installation_status"],
            "installed",
        )

        self.assertFalse(hrms["is_enabled"])
        self.assertFalse(hrms["can_access"])
        self.assertTrue(hrms["can_enable"])
        self.assertFalse(hrms["can_disable"])

    def test_free_module_exposes_free_subscription_metadata(self):
        self.authenticate_as(self.owner)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 200)

        hrms = next(
            module
            for module in response.data
            if module["key"] == "hrms"
        )

        self.assertFalse(hrms["requires_subscription"])
        self.assertIsNone(hrms["monthly_price"])
        self.assertIsNone(hrms["yearly_price"])
        self.assertIsNone(hrms["currency"])

    def test_paid_module_exposes_subscription_pricing(self):
        module = ModuleCatalog.objects.get(key="hrms")
        module.requires_subscription = True
        module.save(update_fields=["requires_subscription"])

        ModuleSubscriptionPrice.objects.create(
            module=module,
            monthly_price="99.00",
            yearly_price="999.00",
            currency=ModuleSubscriptionPrice.Currency.INR,
        )

        self.authenticate_as(self.owner)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 200)

        hrms = next(
            module
            for module in response.data
            if module["key"] == "hrms"
        )

        self.assertTrue(hrms["requires_subscription"])
        self.assertEqual(hrms["monthly_price"], "99.00")
        self.assertEqual(hrms["yearly_price"], "999.00")
        self.assertEqual(hrms["currency"], "INR")

    def test_paid_module_without_pricing_exposes_null_prices(self):
        module = ModuleCatalog.objects.get(key="hrms")
        module.requires_subscription = True
        module.save(update_fields=["requires_subscription"])

        self.authenticate_as(self.owner)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        self.assertEqual(response.status_code, 200)

        hrms = next(
            module
            for module in response.data
            if module["key"] == "hrms"
        )

        self.assertTrue(hrms["requires_subscription"])
        self.assertIsNone(hrms["monthly_price"])
        self.assertIsNone(hrms["yearly_price"])
        self.assertIsNone(hrms["currency"])

    def test_subscription_metadata_exposes_monthly_and_yearly_prices(self):
        module = ModuleCatalog.objects.get(key="project_management")
        module.requires_subscription = True
        module.save(update_fields=["requires_subscription"])

        ModuleSubscriptionPrice.objects.create(
            module=module,
            monthly_price="125.50",
            yearly_price="1255.00",
            currency=ModuleSubscriptionPrice.Currency.INR,
        )

        self.authenticate_as(self.owner)

        response = self.client.get(
            "/api/company-modules/available/"
        )

        project_management = next(
            module
            for module in response.data
            if module["key"] == "project_management"
        )

        self.assertEqual(
            project_management["monthly_price"],
            "125.50",
        )
        self.assertEqual(
            project_management["yearly_price"],
            "1255.00",
        )
        self.assertEqual(project_management["currency"], "INR")

    def test_owner_can_install_module(self):
        self.authenticate_as(self.owner)

        response = self.client.post(
            "/api/company-modules/install/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["module_key"], "hrms")

        self.assertEqual(
            response.data["status"],
            CompanyModule.Status.INSTALLED,
        )

        self.assertTrue(response.data["is_enabled"])

    def test_member_cannot_install_module(self):
        self.authenticate_as(self.member)

        response = self.client.post(
            "/api/company-modules/install/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            CompanyModule.objects.filter(
                company=self.company,
                module_key="hrms",
            ).exists()
        )

    def test_owner_can_disable_module(self):
        module = self.create_module(is_enabled=True)
        self.authenticate_as(self.owner)

        response = self.client.post(
            "/api/company-modules/disable/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            CompanyModule.Status.INSTALLED,
        )

        self.assertFalse(response.data["is_enabled"])

        module.refresh_from_db()

        self.assertEqual(
            module.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertFalse(module.is_enabled)

    def test_owner_can_enable_disabled_module(self):
        module = self.create_module(is_enabled=False)
        self.authenticate_as(self.owner)

        response = self.client.post(
            "/api/company-modules/enable/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            CompanyModule.Status.INSTALLED,
        )

        self.assertTrue(response.data["is_enabled"])

        module.refresh_from_db()

        self.assertTrue(module.is_enabled)

    def test_member_cannot_enable_module(self):
        self.create_module(is_enabled=False)
        self.authenticate_as(self.member)

        response = self.client.post(
            "/api/company-modules/enable/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_member_cannot_disable_module(self):
        self.create_module(is_enabled=True)
        self.authenticate_as(self.member)

        response = self.client.post(
            "/api/company-modules/disable/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_owner_cannot_enable_uninstalled_module(self):
        self.authenticate_as(self.owner)

        response = self.client.post(
            "/api/company-modules/enable/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_owner_can_uninstall_module(self):
        module = self.create_module(is_enabled=True)
        self.authenticate_as(self.owner)

        response = self.client.post(
            "/api/company-modules/uninstall/",
            {"module_key": "hrms"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["status"],
            CompanyModule.Status.UNINSTALLED,
        )

        self.assertFalse(response.data["is_enabled"])

        module.refresh_from_db()

        self.assertEqual(
            module.status,
            CompanyModule.Status.UNINSTALLED,
        )

        self.assertFalse(module.is_enabled)

    def test_disabled_module_remains_in_installed_list(self):
        self.create_module(is_enabled=False)
        self.authenticate_as(self.owner)

        response = self.client.get("/api/company-modules/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["module_key"],
            "hrms",
        )

        self.assertFalse(response.data[0]["is_enabled"])

    def test_uninstalled_module_is_not_in_installed_list(self):
        CompanyModule.objects.create(
            company=self.company,
            module_key="hrms",
            status=CompanyModule.Status.UNINSTALLED,
            is_enabled=False,
            installed_by=self.owner,
        )

        self.authenticate_as(self.owner)

        response = self.client.get("/api/company-modules/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    def test_user_cannot_access_another_company_context(self):
        another_company = Company.objects.create(
            name="Another Company",
            industry="Retail",
            business_email="another@example.com",
            phone="+911234567891",
            address_line_1="Another Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

        self.client.force_authenticate(
            user=self.owner,
            token={"company_id": another_company.id},
        )

        response = self.client.get("/api/company-modules/")

        self.assertEqual(response.status_code, 403)
