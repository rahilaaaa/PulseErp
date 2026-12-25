
from pulse_plugin_sdk import PluginManifest, PluginPermission

from .notification_events import NOTIFICATION_EVENTS

from apps.authorization.catalog import HRMS_PERMISSION_DEFINITIONS


class HRMSPlugin:
    manifest = PluginManifest(
        key="hrms",
        name="HRMS",
        version="1.0.0",
        description="Human Resource Management System",
        api_version="1.0",
        notification_events=NOTIFICATION_EVENTS,
        django_app_config="pulse_plugin_hrms.apps.HRMSConfig",
        url_prefix="hrms",
        url_module="pulse_plugin_hrms.urls",
        permissions=tuple(
            PluginPermission(
                codename=codename,
                name=name,
                description=description,
                is_active=is_active,
            )
            for codename, name, description, is_active
            in HRMS_PERMISSION_DEFINITIONS
        ),
    )

    def register(self, registry):
        registry.register_plugin(self.manifest)


plugin = HRMSPlugin()
