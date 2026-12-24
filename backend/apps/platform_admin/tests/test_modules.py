
from types import SimpleNamespace

from django.contrib.auth.models import Group
from django.test import override_settings
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.platform_admin.permissions import PLATFORM_ADMIN_GROUP
from apps.plugin_manager.models import ModuleCatalog


class FakePluginRegistry:
    def __init__(self, manifests):
        self.manifests = {
            manifest.key: manifest
            for manifest in manifests
        }

    def get_all_plugins(self):
        return tuple(self.manifests.values())

    def get_plugin(self, key):
        return self.manifests.get(key)


HRMS_MANIFEST = SimpleNamespace(
    key="hrms",
    name="HRMS",
    version="1.0.0",
    description="Human Resource Management",
)

PROJECT_MANAGEMENT_MANIFEST = SimpleNamespace(
    key="project_management",
    name="Project Management",
    version="1.0.0",
    description="Project Management",
)

FAKE_REGISTRY = FakePluginRegistry([
    HRMS_MANIFEST,
    PROJECT_MANAGEMENT_MANIFEST,
])


@override_settings(PULSE_PLUGIN_REGISTRY=FAKE_REGISTRY)
class PlatformAdminModuleTests(APITestCase):

    def setUp(self):
        group, _ = Group.objects.get_or_create(
            name=PLATFORM_ADMIN_GROUP
        )

        self.admin = User.objects.create_user(
            email="modules-admin@example.com",
            password="TestPassword123!",
            is_active=True,
        )
        self.admin.groups.add(group)

        self.client.force_authenticate(user=self.admin)

        self.company_one = self.create_company(
            "Nimbus Technologies",
            "nimbus-modules@example.com",
        )

        self.company_two = self.create_company(
            "Lotus Retail",
            "lotus-modules@example.com",
        )

        # HRMS installed for company one.
        CompanyModule.objects.create(
            company=self.company_one,
            module_key="hrms",
            status=CompanyModule.Status.INSTALLED,
        )

        # HRMS uninstalled for company two.
        CompanyModule.objects.create(
            company=self.company_two,
            module_key="hrms",
            status=CompanyModule.Status.UNINSTALLED,
        )

        # Project Management installed for company two.
        CompanyModule.objects.create(
            company=self.company_two,
            module_key="project_management",
            status=CompanyModule.Status.INSTALLED,
        )

        self.list_url = reverse("platform_admin:modules")

    def create_company(self, name, email):
        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=email,
            phone="1234567890",
            address_line_1="123 Main Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def test_module_availability_requires_registered_plugin_code(self):
        planned = ModuleCatalog.objects.create(key="planned", name="Planned module")
        registered = ModuleCatalog.objects.create(key="hrms", name="HRMS")
        urls = {
            catalog.key: reverse("platform_admin:module-availability", kwargs={"module_key": catalog.key})
            for catalog in (planned, registered)
        }
        payload = {"status": ModuleCatalog.Status.AVAILABLE}

        rejected = self.client.patch(urls[planned.key], payload, format="json")
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            rejected.data,
            {"status": "A module must have registered plugin code before it can be made available."},
        )
        planned.refresh_from_db()
        self.assertEqual(planned.status, ModuleCatalog.Status.COMING_SOON)

        accepted = self.client.patch(urls[registered.key], payload, format="json")
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        registered.refresh_from_db()
        self.assertEqual(registered.status, ModuleCatalog.Status.AVAILABLE)
        self.assertTrue(registered.is_registered)
        self.assertEqual(registered.updated_by, self.admin)

    def test_module_list_returns_registered_modules(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 2)

        module_keys = {
            item["key"]
            for item in response.data
        }

        self.assertEqual(
            module_keys,
            {"hrms", "project_management"},
        )

    def test_module_list_returns_manifest_information(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        hrms = next(
            item for item in response.data
            if item["key"] == "hrms"
        )

        self.assertEqual(hrms["name"], "HRMS")
        self.assertEqual(hrms["version"], "1.0.0")
        self.assertEqual(
            hrms["description"],
            "Human Resource Management",
        )

        project_management = next(
            item for item in response.data
            if item["key"] == "project_management"
        )

        self.assertEqual(
            project_management["name"],
            "Project Management",
        )

    def test_module_list_returns_installation_counts(self):
        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        hrms = next(
            item for item in response.data
            if item["key"] == "hrms"
        )

        project_management = next(
            item for item in response.data
            if item["key"] == "project_management"
        )

        self.assertEqual(
            hrms["installed_companies"],
            1,
        )

        self.assertEqual(
            hrms["uninstalled_companies"],
            1,
        )

        self.assertEqual(
            project_management["installed_companies"],
            1,
        )

        self.assertEqual(
            project_management["uninstalled_companies"],
            0,
        )

    def test_module_without_installations_has_zero_counts(self):
        # Remove the Project Management installation record
        # to verify zero counts for a registered module.
        CompanyModule.objects.filter(
            module_key="project_management",
        ).delete()

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        project_management = next(
            item for item in response.data
            if item["key"] == "project_management"
        )

        self.assertEqual(
            project_management["installed_companies"],
            0,
        )

        self.assertEqual(
            project_management["uninstalled_companies"],
            0,
        )

    def test_module_companies_returns_installed_companies_only(self):
        url = reverse(
            "platform_admin:module-companies",
            kwargs={"module_key": "hrms"},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(response.data["count"], 1)

        company = response.data["results"][0]

        self.assertEqual(
            company["company_id"],
            self.company_one.id,
        )

        self.assertEqual(
            company["company_name"],
            "Nimbus Technologies",
        )

        self.assertEqual(
            company["status"],
            CompanyModule.Status.INSTALLED,
        )

    def test_unknown_module_returns_404(self):
        url = reverse(
            "platform_admin:module-companies",
            kwargs={"module_key": "unknown-module"},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unregistered_module_installation_is_not_listed(self):
        CompanyModule.objects.create(
            company=self.company_one,
            module_key="old-plugin",
            status=CompanyModule.Status.INSTALLED,
        )

        response = self.client.get(self.list_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        module_keys = {
            item["key"]
            for item in response.data
        }

        self.assertNotIn("old-plugin", module_keys)
