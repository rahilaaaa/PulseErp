
from django.test import TestCase
from django.core.exceptions import PermissionDenied, ValidationError

from apps.plugin_manager.models import ModuleCatalog
from apps.accounts.models import User
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.company_modules.models import CompanyModule
from apps.company_modules.repositories import is_module_enabled, is_module_installed
from apps.company_modules.services.lifecycle import (
    install_company_module,
    uninstall_company_module,
    enable_company_module,
    disable_company_module,
)


class CompanyModuleServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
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
            user=self.user,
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

        ModuleCatalog.objects.update_or_create(
            key="hrms",
            defaults={
                "name": "HRMS",
                "description": "Human Resource Management",
                "version": "1.0.0",
                "status": ModuleCatalog.Status.AVAILABLE,
                "is_registered": True,
            },
        )

    def create_installed_module(self, is_enabled=True):
        return CompanyModule.objects.create(
            company=self.company,
            module_key="hrms",
            status=CompanyModule.Status.INSTALLED,
            is_enabled=is_enabled,
            installed_by=self.user,
        )

    def test_owner_can_install_hrms(self):
        module = install_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        self.assertEqual(
            module.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertTrue(module.is_enabled)

        self.assertTrue(
            is_module_installed(self.company, "hrms")
        )

        self.assertTrue(
            is_module_enabled(self.company, "hrms")
        )

    def test_owner_can_uninstall_hrms(self):
        install_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        module = uninstall_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        self.assertEqual(
            module.status,
            CompanyModule.Status.UNINSTALLED,
        )

        self.assertFalse(module.is_enabled)

        self.assertFalse(
            is_module_installed(self.company, "hrms")
        )

        self.assertFalse(
            is_module_enabled(self.company, "hrms")
        )

    def test_reinstall_reuses_existing_record(self):
        first = install_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        uninstall_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        second = install_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            CompanyModule.objects.filter(
                company=self.company,
                module_key="hrms",
            ).count(),
            1,
        )

        second.refresh_from_db()

        self.assertEqual(
            second.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertTrue(second.is_enabled)

    def test_owner_can_disable_installed_module(self):
        module = self.create_installed_module(is_enabled=True)

        result = disable_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        result.refresh_from_db()

        self.assertEqual(
            result.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertFalse(result.is_enabled)

        self.assertTrue(
            is_module_installed(self.company, "hrms")
        )

        self.assertFalse(
            is_module_enabled(self.company, "hrms")
        )

        self.assertEqual(module.pk, result.pk)

    def test_owner_can_enable_disabled_module(self):
        self.create_installed_module(is_enabled=False)

        module = enable_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        self.assertEqual(
            module.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertTrue(module.is_enabled)

        self.assertTrue(
            is_module_enabled(self.company, "hrms")
        )

    def test_cannot_enable_uninstalled_module(self):
        with self.assertRaises(ValidationError):
            enable_company_module(
                company=self.company,
                user=self.user,
                module_key="hrms",
            )

    def test_disabling_preserves_installation_record(self):
        module = self.create_installed_module(is_enabled=True)
        original_pk = module.pk

        disable_company_module(
            company=self.company,
            user=self.user,
            module_key="hrms",
        )

        module.refresh_from_db()

        self.assertEqual(module.pk, original_pk)

        self.assertEqual(
            module.status,
            CompanyModule.Status.INSTALLED,
        )

        self.assertFalse(module.is_enabled)

        self.assertIsNone(module.uninstalled_at)

    def test_member_cannot_install_module(self):
        with self.assertRaises(PermissionDenied):
            install_company_module(
                company=self.company,
                user=self.member,
                module_key="hrms",
            )

    def test_member_cannot_enable_module(self):
        self.create_installed_module(is_enabled=False)

        with self.assertRaises(PermissionDenied):
            enable_company_module(
                company=self.company,
                user=self.member,
                module_key="hrms",
            )

    def test_member_cannot_disable_module(self):
        self.create_installed_module(is_enabled=True)

        with self.assertRaises(PermissionDenied):
            disable_company_module(
                company=self.company,
                user=self.member,
                module_key="hrms",
            )
