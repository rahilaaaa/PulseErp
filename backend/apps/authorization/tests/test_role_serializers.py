
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from apps.authorization.catalog import (
    get_permission_category,
    get_permission_category_label,
)
from apps.authorization.models import CompanyRole, Permission
from apps.authorization.serializers import (
    CreateCompanyRoleSerializer,
    PermissionSerializer,
)
from apps.companies.models import Company


class CreateCompanyRoleSerializerTests(TestCase):

    def setUp(self):
        self.company = Company.objects.create(
            name="Test Company",
        )

    def get_serializer(self, data):
        return CreateCompanyRoleSerializer(
            data=data,
            context={"company": self.company},
        )

    def test_creates_custom_role(self):
        serializer = self.get_serializer({
            "name": "HR Manager",
            "description": "Manages HR operations",
        })

        self.assertTrue(serializer.is_valid(), serializer.errors)

        role = serializer.save()

        self.assertEqual(role.company, self.company)
        self.assertEqual(role.name, "HR Manager")
        self.assertEqual(role.slug, "hr-manager")
        self.assertFalse(role.is_system)
        self.assertFalse(role.is_protected)

    def test_rejects_duplicate_role_slug(self):
        CompanyRole.objects.create(
            company=self.company,
            name="HR Manager",
            slug="hr-manager",
        )

        serializer = self.get_serializer({
            "name": "HR Manager",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)

    def test_rejects_invalid_role_name(self):
        serializer = self.get_serializer({
            "name": "!!!",
        })

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)

    def test_requires_company_context(self):
        serializer = CreateCompanyRoleSerializer(
            data={"name": "HR Manager"},
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("name", serializer.errors)


class PermissionCategoryTests(TestCase):

    def test_core_permission_category_and_label(self):
        permission = Permission(
            codename="company.settings.view",
            module_key="core",
            source=Permission.Source.CORE,
        )

        self.assertEqual(get_permission_category(permission), "company")
        self.assertEqual(
            get_permission_category_label(permission),
            "Company",
        )

    def test_plugin_permission_category_uses_module_key(self):
        permission = Permission(
            codename="hrms.employees.view",
            module_key="hrms",
            source=Permission.Source.PLUGIN,
        )

        self.assertEqual(get_permission_category(permission), "hrms")
        self.assertEqual(
            get_permission_category_label(permission),
            "Hrms",
        )

    def test_permission_serializer_exposes_category_metadata(self):
        permission = Permission.objects.create(
            codename="company.settings.view",
            name="View Company Settings",
            module_key="core",
            source=Permission.Source.CORE,
        )

        data = PermissionSerializer(permission).data

        self.assertEqual(data["category"], "company")
        self.assertEqual(data["category_label"], "Company")
