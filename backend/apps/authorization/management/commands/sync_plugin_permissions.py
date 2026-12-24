
import logging

from django.core.management.base import BaseCommand, CommandError

from apps.authorization.services.permission_registration import register_plugin_permissions
from apps.plugin_manager.discovery import discover_plugins


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Synchronize permissions declared by installed Pulse plugins."

    def handle(self, *args, **options):
        result = discover_plugins()

        manifests = result.registry.get_all_plugins()

        successful_plugins = 0
        failed_plugins = 0
        registered_permissions = 0

        self.stdout.write(
            f"Discovered {len(manifests)} valid plugin(s)."
        )

        # Report discovery failures without preventing valid plugins
        # from being synchronized.
        for error in result.errors:
            failed_plugins += 1

            self.stderr.write(
                self.style.ERROR(
                    f"Discovery failed for '{error.entry_point}': "
                    f"{error.message}"
                )
            )

        # Each plugin is synchronized independently.
        # register_plugin_permissions() provides its own transaction.
        for manifest in manifests:
            try:
                permissions = register_plugin_permissions(manifest)

                successful_plugins += 1
                registered_permissions += len(permissions)

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Successfully synchronized plugin "
                        f"'{manifest.key}': {len(permissions)} permission(s)."
                    )
                )

            except Exception as exc:
                failed_plugins += 1

                logger.exception(
                    "Failed to synchronize permissions for plugin '%s'.",
                    manifest.key,
                )

                self.stderr.write(
                    self.style.ERROR(
                        f"Failed to synchronize plugin "
                        f"'{manifest.key}': {exc}"
                    )
                )

        self.stdout.write("")
        self.stdout.write("Plugin permission synchronization summary:")
        self.stdout.write(f"Successful plugins: {successful_plugins}")
        self.stdout.write(f"Failed plugins: {failed_plugins}")
        self.stdout.write(
            f"Processed permission records: {registered_permissions}"
        )

        if failed_plugins:
            raise CommandError(
                f"Plugin permission synchronization completed with "
                f"{failed_plugins} error(s)."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Plugin permission synchronization completed successfully."
            )
        )
