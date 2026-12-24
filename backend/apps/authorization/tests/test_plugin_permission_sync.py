
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase

from pulse_plugin_sdk import PluginManifest, PluginPermission


def create_manifest(key):
    return PluginManifest(
        key=key,
        name=f"{key.upper()} Plugin",
        version="1.0.0",
        description=f"{key} plugin",
        api_version="1.0",
        django_app_config=f"pulse_plugin_{key}.apps.PluginConfig",
        url_prefix=key,
        url_module=f"pulse_plugin_{key}.urls",
        permissions=(
            PluginPermission(
                codename=f"{key}.records.view",
                name="View Records",
                description="View records.",
            ),
        ),
    )


def create_discovery_result(manifests, errors=()):
    return SimpleNamespace(
        registry=SimpleNamespace(
            get_all_plugins=lambda: tuple(manifests),
        ),
        errors=tuple(errors),
    )


class PluginPermissionSyncCommandTests(SimpleTestCase):

    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.register_plugin_permissions"
    )
    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.discover_plugins"
    )
    def test_syncs_valid_plugins(
        self,
        mock_discover,
        mock_register,
    ):
        manifests = [
            create_manifest("hrms"),
            create_manifest("crm"),
        ]

        mock_discover.return_value = create_discovery_result(manifests)
        mock_register.side_effect = [
            [object()],
            [object(), object()],
        ]

        output = StringIO()

        call_command("sync_plugin_permissions", stdout=output)

        self.assertEqual(mock_register.call_count, 2)
        self.assertIn("Successful plugins: 2", output.getvalue())
        self.assertIn("Failed plugins: 0", output.getvalue())
        self.assertIn("Processed permission records: 3", output.getvalue())

    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.register_plugin_permissions"
    )
    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.discover_plugins"
    )
    def test_continues_when_one_plugin_fails(
        self,
        mock_discover,
        mock_register,
    ):
        manifests = [
            create_manifest("hrms"),
            create_manifest("crm"),
        ]

        mock_discover.return_value = create_discovery_result(manifests)

        mock_register.side_effect = [
            RuntimeError("Database registration failed"),
            [object()],
        ]

        output = StringIO()
        errors = StringIO()

        with self.assertRaises(CommandError):
            call_command(
                "sync_plugin_permissions",
                stdout=output,
                stderr=errors,
            )

        self.assertEqual(mock_register.call_count, 2)
        self.assertIn("Successful plugins: 1", output.getvalue())
        self.assertIn("Failed plugins: 1", output.getvalue())
        self.assertIn("crm", output.getvalue())
        self.assertIn("hrms", errors.getvalue())

    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.discover_plugins"
    )
    def test_reports_discovery_errors(self, mock_discover):
        error = SimpleNamespace(
            entry_point="broken_plugin",
            message="Invalid plugin manifest",
        )

        mock_discover.return_value = create_discovery_result(
            [],
            errors=[error],
        )

        output = StringIO()
        errors = StringIO()

        with self.assertRaises(CommandError):
            call_command(
                "sync_plugin_permissions",
                stdout=output,
                stderr=errors,
            )

        self.assertIn("Failed plugins: 1", output.getvalue())
        self.assertIn("broken_plugin", errors.getvalue())

    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.register_plugin_permissions"
    )
    @patch(
        "apps.authorization.management.commands."
        "sync_plugin_permissions.discover_plugins"
    )
    def test_does_not_fail_when_no_plugins_exist(
        self,
        mock_discover,
        mock_register,
    ):
        mock_discover.return_value = create_discovery_result([])

        output = StringIO()

        call_command("sync_plugin_permissions", stdout=output)

        mock_register.assert_not_called()
        self.assertIn("Successful plugins: 0", output.getvalue())
        self.assertIn("Failed plugins: 0", output.getvalue())
