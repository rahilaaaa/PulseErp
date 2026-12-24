
from types import SimpleNamespace

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.authorization.models import Permission
from apps.authorization.services.permission_registration import register_plugin_permissions
from pulse_plugin_sdk import PluginManifest, PluginPermission


def create_manifest(permissions=(), key="hrms"):
    return PluginManifest(
        key=key,
        name="Human Resource Management",
        version="1.0.0",
        description="HRMS plugin",
        api_version="1.0",
        django_app_config="pulse_plugin_hrms.apps.HRMSConfig",
        url_prefix="hrms",
        url_module="pulse_plugin_hrms.urls",
        permissions=tuple(permissions),
    )


class PluginPermissionRegistrationTests(TestCase):

    def setUp(self):
        self.manifest = create_manifest(
            permissions=[
                PluginPermission(
                    codename="hrms.employees.view",
                    name="View Employees",
                    description="View employee records.",
                ),
                PluginPermission(
                    codename="hrms.employees.create",
                    name="Create Employees",
                    description="Create employee records.",
                ),
            ]
        )

    def test_register_new_plugin_permissions(self):
        registered = register_plugin_permissions(self.manifest)

        self.assertEqual(len(registered), 2)
        self.assertEqual(
            Permission.objects.filter(source=Permission.Source.PLUGIN).count(),
            2,
        )

        permission = Permission.objects.get(
            codename="hrms.employees.view"
        )

        self.assertEqual(permission.module_key, "hrms")
        self.assertEqual(permission.source, Permission.Source.PLUGIN)
        self.assertTrue(permission.is_active)

    def test_registration_is_idempotent(self):
        register_plugin_permissions(self.manifest)
        register_plugin_permissions(self.manifest)

        self.assertEqual(
            Permission.objects.filter(
                source=Permission.Source.PLUGIN
            ).count(),
            2,
        )

    def test_existing_plugin_permission_metadata_is_updated(self):
        register_plugin_permissions(self.manifest)

        updated_manifest = create_manifest(
            permissions=[
                PluginPermission(
                    codename="hrms.employees.view",
                    name="View Employee Records",
                    description="Updated description.",
                )
            ]
        )

        register_plugin_permissions(updated_manifest)

        permission = Permission.objects.get(
            codename="hrms.employees.view"
        )

        self.assertEqual(
            permission.name,
            "View Employee Records",
        )
        self.assertEqual(
            permission.description,
            "Updated description.",
        )

    def test_plugin_cannot_overwrite_core_permission(self):
        Permission.objects.create(
            codename="hrms.employees.view",
            name="Core Permission",
            module_key="core",
            source=Permission.Source.CORE,
        )

        with self.assertRaises(ValidationError):
            register_plugin_permissions(self.manifest)

        permission = Permission.objects.get(
            codename="hrms.employees.view"
        )

        self.assertEqual(permission.name, "Core Permission")
        self.assertEqual(permission.source, Permission.Source.CORE)

    def test_plugin_cannot_overwrite_another_plugins_permission(self):
        Permission.objects.create(
            codename="hrms.employees.view",
            name="Existing Plugin Permission",
            module_key="crm",
            source=Permission.Source.PLUGIN,
        )

        with self.assertRaises(ValidationError):
            register_plugin_permissions(self.manifest)

        permission = Permission.objects.get(
            codename="hrms.employees.view"
        )

        self.assertEqual(
            permission.module_key,
            "crm",
        )
        self.assertEqual(
            permission.name,
            "Existing Plugin Permission",
        )

    def test_plugin_cannot_register_permission_outside_its_namespace(self):
        # Core permissions (including billing) are registered by migrations, so compare counts.
        before = Permission.objects.count()
        invalid_manifest = SimpleNamespace(
            key="hrms",
            permissions=(
                SimpleNamespace(
                    codename="crm.contacts.view",
                    name="View Contacts",
                    description="View contacts.",
                ),
            ),
        )

        with self.assertRaises(ValidationError):
            register_plugin_permissions(invalid_manifest)

        self.assertEqual(Permission.objects.count(), before)

    def test_registration_rolls_back_all_permissions_on_failure(self):
        Permission.objects.create(
            codename="hrms.employees.create",
            name="Conflicting Core Permission",
            module_key="core",
            source=Permission.Source.CORE,
        )

        with self.assertRaises(ValidationError):
            register_plugin_permissions(self.manifest)

        # The first permission must also be rolled back.
        self.assertFalse(
            Permission.objects.filter(
                codename="hrms.employees.view"
            ).exists()
        )

        # The existing conflicting permission must remain untouched.
        self.assertEqual(
            Permission.objects.get(
                codename="hrms.employees.create"
            ).name,
            "Conflicting Core Permission",
        )
