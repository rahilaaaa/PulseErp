from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.authorization.presentation import permission_presentation


class PermissionPresentationTests(SimpleTestCase):
    def metadata(self, codename):
        return permission_presentation(SimpleNamespace(codename=codename))

    def test_scoped_hrms_views_have_distinct_columns(self):
        own = self.metadata("hrms.employee.view_own")
        team = self.metadata("hrms.employee.view_team")
        company = self.metadata("hrms.employee.view_all")
        self.assertEqual({own["scope"], team["scope"], company["scope"]}, {"own", "team", "company"})
        self.assertEqual({own["resource_key"], team["resource_key"], company["resource_key"]}, {"hrms.employee"})

    def test_nested_permission_keeps_resource_path(self):
        metadata = self.metadata("hrms.attendance.correction.approve")
        self.assertEqual(metadata["resource_key"], "hrms.attendance.correction")
        self.assertEqual(metadata["action_key"], "approve")

    def test_scope_before_action_is_supported(self):
        metadata = self.metadata("hrms.compensation.own.view")
        self.assertEqual(metadata["resource_key"], "hrms.compensation")
        self.assertEqual(metadata["scope"], "own")

    def test_legacy_view_is_labeled(self):
        metadata = self.metadata("hrms.employee.view")
        self.assertEqual(metadata["scope"], "legacy")
        self.assertIn("direct reports", metadata["scope_note"])
