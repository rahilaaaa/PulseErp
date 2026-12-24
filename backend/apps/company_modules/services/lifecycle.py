from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.authorization.services.permission_registration import register_plugin_permissions
from apps.billing.services.entitlements import (
    SubscriptionRequiredError,
    ensure_module_entitlement,
)
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership
from apps.notifications import core_events
from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import sync_registered_plugins


class ModuleNotAvailableError(Exception):
    """Raised when a plugin is not registered or globally available."""


def _get_plugin_manifest(module_key):
    """Return the manifest for a registered plugin."""
    registry = settings.PULSE_PLUGIN_REGISTRY
    manifest = registry.get_plugin(module_key)

    if manifest is None:
        raise ModuleNotAvailableError(
            f"Module '{module_key}' is not registered in Pulse."
        )

    return manifest


def _get_authorized_membership(company, user):
    """Only active company owners and admins can manage modules."""
    membership = CompanyMembership.objects.filter(
        company=company,
        user=user,
        status=CompanyMembership.Status.ACTIVE,
    ).first()

    if membership is None:
        raise PermissionDenied(
            "You do not have an active membership in this company."
        )

    allowed_roles = {
        CompanyMembership.Role.OWNER,
        CompanyMembership.Role.ADMIN,
    }

    if membership.role not in allowed_roles:
        raise PermissionDenied(
            "Only company owners and admins can manage modules."
        )

    return membership


@transaction.atomic
def install_company_module(company, user, module_key, subscription=None):
    """
    Install or reinstall a globally available plugin.

    New installations are enabled automatically.
    """
    _get_authorized_membership(company, user)

    manifest = _get_plugin_manifest(module_key)

    sync_registered_plugins()

    catalog = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(key=module_key)
        .first()
    )

    if catalog is None:
        raise ModuleNotAvailableError(
            f"{manifest.name} is not registered in the module catalog. "
            "Please contact your platform administrator."
        )

    if not catalog.is_registered:
        raise ModuleNotAvailableError(
            f"{catalog.name} is no longer registered in Pulse. "
            "Please contact your platform administrator."
        )

    if catalog.status != ModuleCatalog.Status.AVAILABLE:
        module_status = catalog.get_status_display()

        raise ModuleNotAvailableError(
            f"{catalog.name} is currently {module_status.lower()} "
            "and cannot be installed. "
            "Please contact your platform administrator."
        )

    # Publish the module's permissions so roles can use them. Safe to
    # repeat: registration updates existing records in place.
    register_plugin_permissions(manifest)

    now = timezone.now()

    module, created = CompanyModule.objects.select_for_update().get_or_create(
        company=company,
        module_key=module_key,
        defaults={
            "status": CompanyModule.Status.INSTALLED,
            "is_enabled": True,
            "installed_by": user,
            "installed_at": now,
            "uninstalled_at": None,
        },
    )

    try:
        ensure_module_entitlement(
            company,
            catalog,
            installation=None if created else module,
            subscription=subscription,
        )
    except SubscriptionRequiredError as exc:
        raise ValidationError(str(exc))

    if subscription is not None:
        module.entitlement_type = CompanyModule.EntitlementType.PAID
        module.entitlement_subscription_id = subscription.id
        module.entitlement_expires_at = subscription.expires_at
        module.save(update_fields=[
            "entitlement_type",
            "entitlement_subscription_id",
            "entitlement_expires_at",
            "updated_at",
        ])
    elif created:
        if not catalog.requires_subscription:
            module.entitlement_type = CompanyModule.EntitlementType.FREE
            module.save(update_fields=["entitlement_type", "updated_at"])

    if not created:
        module.status = CompanyModule.Status.INSTALLED
        module.is_enabled = True
        module.installed_by = user
        module.installed_at = now
        module.uninstalled_at = None

        module.save(
            update_fields=[
                "status",
                "is_enabled",
                "installed_by",
                "installed_at",
                "uninstalled_at",
                "updated_at",
            ]
        )

    core_events.module_changed(company, module_key, "installed", actor=user)
    return module


@transaction.atomic
def uninstall_company_module(company, user, module_key):
    """
    Uninstall a module without deleting its data.

    Uninstallation is possible even if the plugin is no longer
    registered or globally available.
    """
    _get_authorized_membership(company, user)

    module = (
        CompanyModule.objects
        .select_for_update()
        .filter(
            company=company,
            module_key=module_key,
        )
        .first()
    )

    if module is None:
        raise ValidationError(
            "This module has not been installed for this company."
        )

    if module.status == CompanyModule.Status.UNINSTALLED:
        return module

    module.status = CompanyModule.Status.UNINSTALLED
    module.is_enabled = False
    module.uninstalled_at = timezone.now()

    module.save(
        update_fields=[
            "status",
            "is_enabled",
            "uninstalled_at",
            "updated_at",
        ]
    )

    core_events.module_changed(company, module_key, "uninstalled", actor=user)
    return module


@transaction.atomic
def enable_company_module(company, user, module_key):
    """Enable an already-installed and registered module."""
    _get_authorized_membership(company, user)

    module = (
        CompanyModule.objects
        .select_for_update()
        .filter(
            company=company,
            module_key=module_key,
            status=CompanyModule.Status.INSTALLED,
        )
        .first()
    )

    if module is None:
        raise ValidationError(
            "Install this module before enabling it."
        )

    if module.is_enabled:
        return module

    _get_plugin_manifest(module_key)

    catalog = ModuleCatalog.objects.filter(
            key=module_key,
    ).first()

    if catalog is None:
        raise ModuleNotAvailableError(
            f"Module '{module_key}' is not registered in the module catalog."
        )

    try:    
        ensure_module_entitlement(company, catalog, module)
    except SubscriptionRequiredError as exc:
        raise ValidationError(str(exc))

    module.is_enabled = True
    module.save(update_fields=["is_enabled", "updated_at"])

    core_events.module_changed(company, module_key, "enabled", actor=user)
    return module


@transaction.atomic
def disable_company_module(company, user, module_key):
    """Disable a module without uninstalling it or deleting its data."""
    _get_authorized_membership(company, user)

    module = (
        CompanyModule.objects
        .select_for_update()
        .filter(
            company=company,
            module_key=module_key,
            status=CompanyModule.Status.INSTALLED,
        )
        .first()
    )

    if module is None:
        raise ValidationError(
            "This module is not installed for this company."
        )

    if not module.is_enabled:
        return module

    module.is_enabled = False
    module.save(update_fields=["is_enabled", "updated_at"])

    core_events.module_changed(company, module_key, "disabled", actor=user)
    return module
