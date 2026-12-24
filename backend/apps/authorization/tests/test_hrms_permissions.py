from importlib import import_module

from django.test import TestCase
from rest_framework.test import APIRequestFactory

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.catalog import HRMS_PERMISSION_DEFINITIONS
from apps.company_modules.models import CompanyModule
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_hrms.permissions import HasHRMSPermission
from pulse_plugin_hrms.plugin import plugin
from apps.authorization.services.permission_registration import register_plugin_permissions


normalize_hrms_permissions = import_module(
    "apps.authorization.migrations.0004_normalize_hrms_permissions"
).normalize_hrms_permissions


class CanonicalHRMSPermissionTests(TestCase):
    def test_manifest_uses_the_canonical_registry(self):
        manifest_codenames = {
            permission.codename
            for permission in plugin.manifest.permissions
        }
        registry_codenames = {
            definition[0]
            for definition in HRMS_PERMISSION_DEFINITIONS
        }

        self.assertEqual(manifest_codenames, registry_codenames)
        self.assertEqual(len(manifest_codenames), len(plugin.manifest.permissions))

    def test_registration_is_idempotent_and_preserves_activation_policy(self):
        register_plugin_permissions(plugin.manifest)
        register_plugin_permissions(plugin.manifest)

        permissions = Permission.objects.filter(module_key="hrms")
        self.assertEqual(
            permissions.count(),
            len(HRMS_PERMISSION_DEFINITIONS),
        )
        self.assertEqual(
            permissions.values("codename").distinct().count(),
            permissions.count(),
        )

        expected_active = {
            codename
            for codename, _name, _description, is_active
            in HRMS_PERMISSION_DEFINITIONS
            if is_active
        }
        actual_active = set(
            permissions.filter(is_active=True).values_list(
                "codename",
                flat=True,
            )
        )
        self.assertEqual(actual_active, expected_active)

    def test_company_role_can_receive_canonical_hrms_permission(self):
        register_plugin_permissions(plugin.manifest)
        company = self.create_company()
        role = CompanyRole.objects.create(
            company=company,
            name="HR Manager",
            slug="hr-manager",
        )
        permission = Permission.objects.get(
            codename="hrms.employee.view",
        )

        RolePermission.objects.create(role=role, permission=permission)

        self.assertTrue(
            RolePermission.objects.filter(
                role=role,
                permission=permission,
            ).exists()
        )

    def test_legacy_assignments_are_transferred_during_normalization(self):
        register_plugin_permissions(plugin.manifest)
        company = self.create_company()
        role = CompanyRole.objects.create(
            company=company,
            name="Legacy HR Manager",
            slug="legacy-hr-manager",
        )
        legacy = Permission.objects.create(
            codename="hrms.employees.view",
            name="Legacy employee view",
            module_key="hrms",
            source=Permission.Source.PLUGIN,
            is_active=False,
        )
        RolePermission.objects.create(role=role, permission=legacy)

        class LiveApps:
            @staticmethod
            def get_model(app_label, model_name):
                return {
                    ("authorization", "Permission"): Permission,
                    ("authorization", "RolePermission"): RolePermission,
                }[(app_label, model_name)]

        normalize_hrms_permissions(LiveApps(), None)

        self.assertFalse(
            Permission.objects.filter(
                codename="hrms.employees.view",
            ).exists()
        )
        self.assertTrue(
            RolePermission.objects.filter(
                role=role,
                permission__codename="hrms.employee.view",
            ).exists()
        )

    def test_hrms_guard_requires_module_access_in_addition_to_permission(self):
        register_plugin_permissions(plugin.manifest)
        user = User.objects.create_user(
            email="hrms-user@example.com",
            password="TestPassword123!",
        )
        company = self.create_company()
        membership = CompanyMembership.objects.create(
            user=user,
            company=company,
            status=CompanyMembership.Status.ACTIVE,
        )
        role = CompanyRole.objects.create(
            company=company,
            name="HR Manager",
            slug="hr-manager",
        )
        MembershipRole.objects.create(membership=membership, role=role)
        permission = Permission.objects.get(
            codename="hrms.employee.view",
        )
        RolePermission.objects.create(role=role, permission=permission)
        catalog = ModuleCatalog.objects.create(
            key="hrms",
            name="HRMS",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=False,
        )
        request = APIRequestFactory().get("/api/plugins/hrms/")
        request.user = user
        request.auth = {"company_id": company.id}

        view = type("HRMSView", (), {"required_permission": "hrms.employee.view"})()
        guard = HasHRMSPermission()

        self.assertFalse(guard.has_permission(request, view))

        CompanyModule.objects.create(
            company=company,
            module_key="hrms",
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
            installed_by=user,
        )

        self.assertTrue(guard.has_permission(request, view))

        catalog.requires_subscription = True
        catalog.save(update_fields=["requires_subscription"])
        self.assertTrue(guard.has_permission(request, view))

        # A genuinely paid installation still requires its own subscription;
        # changing the catalog alone does not revoke a free entitlement.
        CompanyModule.objects.filter(company=company, module_key="hrms").update(
            entitlement_type=CompanyModule.EntitlementType.PAID,
        )
        self.assertFalse(guard.has_permission(request, view))

    def create_company(self):
        return Company.objects.create(
            name="HRMS Test Company",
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
