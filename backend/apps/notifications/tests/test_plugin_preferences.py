from dataclasses import replace
from datetime import timedelta

from django.contrib.auth.models import Group
from django.test import SimpleTestCase
from django.utils import timezone
from pulse_plugin_sdk import PluginNotificationEvent, PluginPermission

from apps.billing.models import CompanyModuleSubscription
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership
from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.tests.test_discovery import create_manifest

from ..events import CORE_EVENTS, build_event_catalog
from ..models import NotificationPreference
from .test_notifications import API, NotificationTestCase, grant


class ManifestEventTests(SimpleTestCase):
    def test_catalog_includes_only_registered_plugins(self):
        manifest = create_manifest()
        self.assertEqual(build_event_catalog([manifest])[0], CORE_EVENTS)
        event = PluginNotificationEvent(
            "hrms.example", "Example", "Example notification", permission="hrms.example.view",
        )
        manifest = replace(
            manifest, permissions=(PluginPermission("hrms.example.view", "View"),),
            notification_events=(event,),
        )
        events, labels = build_event_catalog([manifest])
        self.assertEqual(events[event.event_type].module, "hrms")
        self.assertEqual(labels["hrms"], manifest.name)

    def test_invalid_manifest_events_are_rejected(self):
        event = PluginNotificationEvent("hrms.example", "Example", "Example notification")
        for definitions in [
            (event, event),
            (replace(event, event_type="other.example"),),
            (replace(event, permission="hrms.unknown"),),
        ]:
            with self.subTest(definitions=definitions), self.assertRaises(ValueError):
                replace(create_manifest(), notification_events=definitions)


class PluginPreferenceTests(NotificationTestCase):
    url = f"{API}preferences/"
    holiday = "hrms.holiday.announced"
    review = "project_management.submission.awaiting_review"

    def setUp(self):
        super().setUp()
        grant(
            self.alice_membership, "notifications.preferences.manage", "billing.manage",
            "hrms.holiday.view", "project_management.submissions.review", "hrms.leave.request",
        )
        self.alice_membership.role = CompanyMembership.Role.OWNER
        self.alice_membership.save()
        self.act_as(self.alice, self.company)
        for key in ("hrms", "project_management"):
            ModuleCatalog.objects.update_or_create(
                key=key, defaults={"name": key, "status": ModuleCatalog.Status.AVAILABLE,
                                   "is_registered": True},
            )

    def install(self, key, company=None):
        return CompanyModule.objects.create(
            company=company or self.company, module_key=key, is_enabled=True,
        )

    def preferences(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return {item["event_type"]: item for item in response.data}

    def modules(self):
        return {item["module"] for item in self.preferences().values()}

    def test_owner_only_sees_enabled_plugins_in_active_company(self):
        self.assertEqual(self.modules(), {"core", "billing"})
        self.install("hrms")
        self.install("project_management", self.other)
        self.assertEqual(self.modules(), {"core", "billing", "hrms"})
        self.assertEqual(self.preferences()[self.holiday]["module_label"], "HRMS")
        self.install("project_management")
        self.assertEqual(self.modules(), {"core", "billing", "hrms", "project_management"})
        self.assertEqual(self.preferences()[self.review]["module_label"], "Project Management")
        other_member = CompanyMembership.objects.get(company=self.other, user=self.alice)
        grant(other_member, "notifications.preferences.manage", "hrms.holiday.view",
              "project_management.submissions.review")
        self.act_as(self.alice, self.other)
        self.assertEqual(self.modules(), {"core", "project_management"})

    def test_disabling_or_uninstalling_preserves_saved_choices(self):
        for key, event in [("hrms", self.holiday), ("project_management", self.review)]:
            with self.subTest(module=key):
                installation = self.install(key)
                choice = {"event_type": event, "email": True, "in_app": False}
                response = self.client.put(self.url, [choice], format="json")
                self.assertEqual(response.status_code, 200)
                installation.is_enabled = False
                installation.save()
                self.assertNotIn(key, self.modules())
                installation.is_enabled = True
                installation.save()
                self.assertTrue(self.preferences()[event]["email"])
                installation.status = CompanyModule.Status.UNINSTALLED
                installation.save()
                self.assertNotIn(key, self.modules())
                installation.status = CompanyModule.Status.INSTALLED
                installation.save()
                self.assertFalse(self.preferences()[event]["in_app"])

    def test_hidden_event_rejects_entire_batch(self):
        self.install("hrms")
        response = self.client.put(self.url, [
            {"event_type": self.holiday, "email": True, "in_app": False},
            {"event_type": self.review, "email": True, "in_app": False},
        ], format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(NotificationPreference.objects.filter(user=self.alice).exists())

    def test_member_requires_event_permission(self):
        self.install("hrms")
        self.install("project_management")
        member = CompanyMembership.objects.get(company=self.company, user=self.bob)
        grant(member, "notifications.preferences.manage", "hrms.leave.request",
              "project_management.submissions.review")
        self.act_as(self.bob, self.company)
        items = self.preferences()
        self.assertIn("hrms.leave.decided", items)
        self.assertIn(self.review, items)
        self.assertNotIn(self.holiday, items)
        self.assertNotIn("project_management.submission.approved", items)
        response = self.client.put(self.url, [
            {"event_type": self.holiday, "email": True, "in_app": True},
        ], format="json")
        self.assertEqual(response.status_code, 400)

    def test_expired_subscription_and_global_availability(self):
        installation = self.install("hrms")
        module = ModuleCatalog.objects.get(key="hrms")
        now = timezone.now()
        subscription = CompanyModuleSubscription.objects.create(
            company=self.company, module=module, billing_cycle="monthly", price_amount=100,
            status="active", starts_at=now - timedelta(days=31), expires_at=now - timedelta(days=1),
        )
        installation.entitlement_type = CompanyModule.EntitlementType.PAID
        installation.entitlement_subscription_id = subscription.pk
        installation.save()
        self.assertNotIn("hrms", self.modules())
        subscription.expires_at = now + timedelta(days=30)
        subscription.save()
        self.assertIn("hrms", self.modules())
        module.status = ModuleCatalog.Status.MAINTENANCE
        module.save()
        self.assertNotIn("hrms", self.modules())

    def test_platform_scope_only_allows_platform_events(self):
        self.install("hrms")
        url = self.url + "?scope=platform"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.alice.groups.add(Group.objects.get_or_create(name="Platform Admin")[0])
        self.assertEqual({item["module"] for item in self.client.get(url).data}, {"platform"})
        response = self.client.put(url, [
            {"event_type": self.holiday, "email": True, "in_app": True},
        ], format="json")
        self.assertEqual(response.status_code, 400)
