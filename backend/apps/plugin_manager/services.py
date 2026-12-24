
from django.conf import settings
from django.db import transaction

from .models import ModuleCatalog


@transaction.atomic
def sync_registered_plugins():
    """
    Synchronize runtime plugin manifests with the persistent catalog.

    Existing installations are preserved.
    Newly discovered plugins default to COMING_SOON.
    Administrator lifecycle decisions are never overwritten.
    """
    # Lazy import avoids unnecessary cross-app import coupling.
    from apps.company_modules.models import CompanyModule

    registry = settings.PULSE_PLUGIN_REGISTRY

    installed_keys = set(
        CompanyModule.objects.filter(
            status=CompanyModule.Status.INSTALLED
        ).values_list("module_key", flat=True).distinct()
    )

    manifests = registry.get_all_plugins()
    registered_keys = set()

    for manifest in manifests:
        registered_keys.add(manifest.key)

        ModuleCatalog.objects.get_or_create(
            key=manifest.key,
            defaults={
                "name": manifest.name,
                "description": manifest.description or "",
                "version": manifest.version,
                "status": (
                    ModuleCatalog.Status.AVAILABLE
                    if manifest.key in installed_keys
                    else ModuleCatalog.Status.COMING_SOON
                ),
                "is_registered": True,
            },
        )

        # Update technical metadata only.
        ModuleCatalog.objects.filter(
            key=manifest.key
        ).update(
            name=manifest.name,
            description=manifest.description or "",
            version=manifest.version,
            is_registered=True,
        )

    # Preserve catalog records and lifecycle decisions for plugins
    # that are no longer present in the current deployment.
    ModuleCatalog.objects.exclude(
        key__in=registered_keys
    ).filter(
        is_registered=True
    ).update(is_registered=False)


def get_registered_plugin(module_key):
    return settings.PULSE_PLUGIN_REGISTRY.get_plugin(module_key)


@transaction.atomic
def set_module_status(module_key, status, user=None):
    """
    Change global module lifecycle status.

    AVAILABLE requires registered plugin code.
    """
    if status not in ModuleCatalog.Status.values:
        raise ValueError("Invalid module lifecycle status.")

    catalog = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(key=module_key)
        .first()
    )

    if catalog is None:
        raise ModuleCatalog.DoesNotExist(
            f"Module '{module_key}' was not found."
        )

    if (
        status == ModuleCatalog.Status.AVAILABLE
        and get_registered_plugin(module_key) is None
    ):
        raise ValueError(
            "A module must have registered plugin code before it "
            "can be made available."
        )

    catalog.status = status
    catalog.is_registered = (
        get_registered_plugin(module_key) is not None
    )
    catalog.updated_by = user

    catalog.save(
        update_fields=[
            "status",
            "is_registered",
            "updated_by",
            "updated_at",
        ]
    )

    return catalog
