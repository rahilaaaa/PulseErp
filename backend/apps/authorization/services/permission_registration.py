from django.core.exceptions import ValidationError
from django.db import transaction
from pulse_plugin_sdk import PluginManifest

from apps.authorization.models import Permission


@transaction.atomic
def register_permissions(definitions):
    """
    Register trusted Pulse core permissions.

    Core registration cannot overwrite permissions owned by plugins.
    """

    registered = []

    for definition in definitions:
        codename = definition["codename"]

        if (
            definition["source"] != Permission.Source.CORE
            or definition["module_key"] != "core"
        ):
            raise ValidationError(
                f"Core registration cannot register '{codename}' "
                "with a non-core source or module."
            )

        permission, created = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": definition["name"],
                "description": definition.get("description", ""),
                "module_key": "core",
                "source": Permission.Source.CORE,
                "is_active": True,
            },
        )

        if not created:
            if (
                permission.source != Permission.Source.CORE
                or permission.module_key != "core"
            ):
                raise ValidationError(
                    f"Permission '{codename}' is already owned "
                    "by another source."
                )

            permission.name = definition["name"]
            permission.description = definition.get("description", "")
            permission.is_active = True

            permission.save(
                update_fields=[
                    "name",
                    "description",
                    "is_active",
                    "updated_at",
                ]
            )

        registered.append(permission)

    return registered


@transaction.atomic
def register_plugin_permissions(manifest: PluginManifest):
    """
    Register permissions declared by a validated plugin.

    A plugin can only register permissions in its own namespace.
    Existing permissions owned by another source cannot be overwritten.
    """

    registered = []

    for definition in manifest.permissions:
        codename = definition.codename

        if not codename.startswith(f"{manifest.key}."):
            raise ValidationError(
                f"Plugin '{manifest.key}' cannot register "
                f"permission '{codename}'."
            )

        permission, created = Permission.objects.get_or_create(
            codename=codename,
            defaults={
                "name": definition.name,
                "description": definition.description,
                "module_key": manifest.key,
                "source": Permission.Source.PLUGIN,
                "is_active": definition.is_active,
            },
        )

        if not created:
            if (
                permission.source != Permission.Source.PLUGIN
                or permission.module_key != manifest.key
            ):
                raise ValidationError(
                    f"Permission '{codename}' is already owned "
                    "by another source."
                )

            permission.name = definition.name
            permission.description = definition.description
            permission.is_active = definition.is_active

            permission.save(
                update_fields=[
                    "name",
                    "description",
                    "is_active",
                    "updated_at",
                ]
            )

        registered.append(permission)

    return registered
