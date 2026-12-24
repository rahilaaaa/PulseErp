from types import SimpleNamespace
from importlib import import_module

from django.test import TestCase

from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
reconcile_project_permissions = import_module(
    "pulse_plugin_project_management.migrations.0002_reconcile_project_permissions"
).reconcile_project_permissions


class LegacyProjectPermissionMigrationTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(
            name="Permission Migration Co", industry="Technology",
            business_email="migration@example.test", phone="+911234567890",
            address_line_1="1 Test Road", city="Kannur", state="Kerala",
            postal_code="670001", country="India", status=Company.Status.ACTIVE,
        )
        self.role = CompanyRole.objects.create(
            company=self.company, name="Project Team", slug="project-team",
        )

    def test_active_legacy_access_is_mapped_without_losing_role_grants(self):
        view = Permission.objects.create(
            codename="projects.view", name="View projects", module_key="projects",
            source=Permission.Source.CORE, is_active=True,
        )
        manage = Permission.objects.create(
            codename="projects.manage", name="Manage projects", module_key="projects",
            source=Permission.Source.CORE, is_active=True,
        )
        RolePermission.objects.create(role=self.role, permission=view)
        RolePermission.objects.create(role=self.role, permission=manage)
        models = {"Permission": Permission, "RolePermission": RolePermission}
        historical_apps = SimpleNamespace(get_model=lambda app, name: models[name])

        reconcile_project_permissions(historical_apps, None)

        grants = set(RolePermission.objects.filter(role=self.role).values_list("permission__codename", flat=True))
        self.assertEqual(grants, {
            "project_management.projects.view_all",
            "project_management.projects.create",
            "project_management.projects.update",
        })
        self.assertFalse(Permission.objects.filter(codename__in=["projects.view", "projects.manage"]).exists())

    def test_active_core_manage_grants_survive_inactive_plugin_duplicates(self):
        legacy_manage = Permission.objects.create(
            codename="projects.manage", name="Manage projects", module_key="projects",
            source=Permission.Source.CORE, is_active=True,
        )
        inactive_create = Permission.objects.create(
            codename="project_management.projects.create", name="Create projects",
            module_key="project_management", source=Permission.Source.PLUGIN,
            is_active=False,
        )
        RolePermission.objects.create(role=self.role, permission=legacy_manage)
        RolePermission.objects.create(role=self.role, permission=inactive_create)
        models = {"Permission": Permission, "RolePermission": RolePermission}
        historical_apps = SimpleNamespace(get_model=lambda app, name: models[name])

        reconcile_project_permissions(historical_apps, None)

        grants = set(RolePermission.objects.filter(role=self.role).values_list("permission__codename", flat=True))
        self.assertEqual(grants, {
            "project_management.projects.create",
            "project_management.projects.update",
        })

    def test_inactive_legacy_permission_does_not_create_effective_access(self):
        legacy = Permission.objects.create(
            codename="projects.view", name="View projects", module_key="projects",
            source=Permission.Source.CORE, is_active=False,
        )
        RolePermission.objects.create(role=self.role, permission=legacy)
        models = {"Permission": Permission, "RolePermission": RolePermission}
        historical_apps = SimpleNamespace(get_model=lambda app, name: models[name])

        reconcile_project_permissions(historical_apps, None)

        self.assertFalse(RolePermission.objects.filter(role=self.role).exists())
        self.assertFalse(Permission.objects.filter(codename="projects.view").exists())
        migrated = Permission.objects.get(codename="project_management.projects.view_all")
        self.assertFalse(migrated.is_active)

    def test_active_legacy_plugin_view_permission_moves_to_view_all(self):
        legacy = Permission.objects.create(
            codename="project_management.projects.view", name="View projects",
            module_key="project_management", source=Permission.Source.PLUGIN,
            is_active=True,
        )
        RolePermission.objects.create(role=self.role, permission=legacy)
        models = {"Permission": Permission, "RolePermission": RolePermission}
        historical_apps = SimpleNamespace(get_model=lambda app, name: models[name])

        reconcile_project_permissions(historical_apps, None)

        self.assertTrue(RolePermission.objects.filter(
            role=self.role, permission__codename="project_management.projects.view_all",
        ).exists())
        self.assertFalse(Permission.objects.filter(codename=legacy.codename).exists())

    def test_inactive_retained_permission_cannot_become_access_after_plugin_sync(self):
        legacy = Permission.objects.create(
            codename="project_management.projects.create", name="Create projects",
            module_key="project_management", source=Permission.Source.PLUGIN,
            is_active=False,
        )
        RolePermission.objects.create(role=self.role, permission=legacy)
        models = {"Permission": Permission, "RolePermission": RolePermission}
        historical_apps = SimpleNamespace(get_model=lambda app, name: models[name])

        reconcile_project_permissions(historical_apps, None)

        self.assertFalse(RolePermission.objects.filter(role=self.role).exists())
