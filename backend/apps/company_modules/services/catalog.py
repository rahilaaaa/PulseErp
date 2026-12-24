from apps.billing.services.entitlements import (
    SubscriptionRequiredError,
    ensure_module_entitlement,
)
from apps.company_modules.models import CompanyModule
from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import sync_registered_plugins


def get_available_modules(company):
    """
    Return the module catalog with company-specific installation
    and enablement states.

    Global lifecycle status controls new installations only.
    Existing installations can remain enabled independently.
    """
    sync_registered_plugins()

    installed_modules = {
        module.module_key: module
        for module in CompanyModule.objects.filter(company=company)
    }

    catalog_modules = (
        ModuleCatalog.objects
        .select_related("subscription_price")
        .all()
        .order_by("name")
    )

    result = []

    for module in catalog_modules:
        company_module = installed_modules.get(module.key)

        subscription_price = getattr(
            module,
            "subscription_price",
            None,
        )

        is_installed = (
            company_module is not None
            and company_module.status == CompanyModule.Status.INSTALLED
        )

        is_enabled = (
            is_installed
            and company_module.is_enabled
        )

        can_install = (
            module.status == ModuleCatalog.Status.AVAILABLE
            and module.is_registered
            and not is_installed
        )

        can_enable = (
            is_installed
            and not is_enabled
            and module.is_registered
        )

        can_disable = is_installed and is_enabled

        can_access = is_installed and is_enabled and module.is_registered
        if can_access:
            try:
                ensure_module_entitlement(company, module, company_module)
            except SubscriptionRequiredError:
                can_access = False

        if is_installed:
            installation_status = "installed"
        elif company_module is not None:
            installation_status = "uninstalled"
        else:
            installation_status = "not_installed"

        result.append({
            "key": module.key,
            "name": module.name,
            "version": module.version,
            "description": module.description,
            "status": module.status,
            "is_registered": module.is_registered,
            "requires_subscription": module.requires_subscription,
            "monthly_price": (
                subscription_price.monthly_price
                if subscription_price is not None
                else None
            ),
            "yearly_price": (
                subscription_price.yearly_price
                if subscription_price is not None
                else None
            ),
            "currency": (
                subscription_price.currency
                if subscription_price is not None
                else None
            ),
            "installation_status": installation_status,
            "is_enabled": is_enabled,
            "can_install": can_install,
            "can_enable": can_enable,
            "can_disable": can_disable,
            "can_access": can_access,
        })

    return result
