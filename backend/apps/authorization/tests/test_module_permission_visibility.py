from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.authorization.models import Permission
from apps.company_modules.models import CompanyModule
from apps.company_modules.services.lifecycle import (
    disable_company_module,
    enable_company_module,
    install_company_module,
    uninstall_company_module,
)
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.plugin_manager.models import ModuleCatalog


CATALOG_URL = "/api/authorization/permissions/"


class ModulePermissionVisibilityTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="TestPassword123!",
        )

        self.company = Company.objects.create(
            name="Visibility Co",
            industry="Technology",
            business_email="visibility@example.com",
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

        # Plugin permissions are published at install time, so start
        # from a catalog without any HRMS permissions.
        Permission.objects.filter(
            source=Permission.Source.PLUGIN,
        ).delete()

        # The catalog endpoint requires roles.permissions.view, which is a
        # core permission. Seed core permissions as deployment does.
        call_command("seed_core_permissions", verbosity=0)

        ModuleCatalog.objects.update_or_create(
            key="hrms",
            defaults={
                "name": "HRMS",
                "description": "HRMS",
                "version": "1.0.0",
                "status": ModuleCatalog.Status.AVAILABLE,
                "is_registered": True,
            },
        )

        self.client.force_authenticate(
            user=self.owner,
            token={"company_id": self.company.id},
        )

    def hrms_codenames_in_catalog(self):
        response = self.client.get(CATALOG_URL)
        self.assertEqual(response.status_code, 200)
        return {
            item["codename"]
            for item in response.data
            if item["module_key"] == "hrms"
        }

    def test_installing_module_registers_its_permissions(self):
        self.assertFalse(
            Permission.objects.filter(module_key="hrms").exists()
        )

        install_company_module(self.company, self.owner, "hrms")

        self.assertTrue(
            Permission.objects.filter(
                module_key="hrms",
                source=Permission.Source.PLUGIN,
                codename="hrms.employee.view",
            ).exists()
        )

    def test_plugin_permissions_hidden_until_module_is_installed(self):
        self.assertEqual(self.hrms_codenames_in_catalog(), set())

    def test_installed_and_enabled_module_permissions_are_visible(self):
        install_company_module(self.company, self.owner, "hrms")

        codenames = self.hrms_codenames_in_catalog()

        self.assertIn("hrms.employee.view", codenames)
        self.assertIn("hrms.attendance.check_in", codenames)

    def test_disabled_module_permissions_are_hidden_and_return_on_enable(self):
        install_company_module(self.company, self.owner, "hrms")
        disable_company_module(self.company, self.owner, "hrms")

        self.assertEqual(self.hrms_codenames_in_catalog(), set())

        enable_company_module(self.company, self.owner, "hrms")

        self.assertIn(
            "hrms.employee.view",
            self.hrms_codenames_in_catalog(),
        )

    def test_uninstalled_module_permissions_are_hidden(self):
        install_company_module(self.company, self.owner, "hrms")
        uninstall_company_module(self.company, self.owner, "hrms")

        self.assertEqual(self.hrms_codenames_in_catalog(), set())

    def test_core_permissions_are_always_visible(self):
        Permission.objects.get_or_create(
            codename="dashboard.view",
            defaults={
                "name": "View Dashboard",
                "description": "Access the dashboard.",
                "module_key": "core",
                "source": Permission.Source.CORE,
            },
        )

        response = self.client.get(CATALOG_URL)

        codenames = {item["codename"] for item in response.data}
        self.assertIn("dashboard.view", codenames)
