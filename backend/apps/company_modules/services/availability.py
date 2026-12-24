from apps.billing.services.entitlements import (
    SubscriptionRequiredError,
    ensure_module_entitlement,
)
from apps.company_modules.models import CompanyModule
from apps.plugin_manager.models import ModuleCatalog


def module_available_for_company(company, module_key):
    """True when the module is registered and available globally, installed
    and enabled for the company, and its entitlement is in good standing.

    Used by request permissions and by background jobs, which have no request.
    """
    module = ModuleCatalog.objects.filter(
        key=module_key,
        is_registered=True,
        status=ModuleCatalog.Status.AVAILABLE,
    ).first()
    if module is None:
        return False

    installation = CompanyModule.objects.filter(
        company=company,
        module_key=module_key,
        status=CompanyModule.Status.INSTALLED,
        is_enabled=True,
    ).first()
    if installation is None:
        return False

    # Match installation/enablement and module-list entitlement checks.
    # A catalog price change must not revoke a preserved free entitlement
    # or remove the subscription requirement from a paid installation.
    try:
        ensure_module_entitlement(company, module, installation)
    except SubscriptionRequiredError:
        return False
    return True
