from apps.company_modules.models import CompanyModule


def get_company_modules(company):
    """
    Return all currently installed modules, including disabled ones.
    """
    return CompanyModule.objects.filter(
        company=company,
        status=CompanyModule.Status.INSTALLED,
    ).order_by("module_key")


def get_enabled_module_keys(company):
    """Keys of modules installed and enabled for the company."""
    return set(
        CompanyModule.objects.filter(
            company=company,
            status=CompanyModule.Status.INSTALLED,
            is_enabled=True,
        ).values_list("module_key", flat=True)
    )


def is_module_installed(company, module_key):
    """Check whether a module is installed for a company."""
    return CompanyModule.objects.filter(
        company=company,
        module_key=module_key,
        status=CompanyModule.Status.INSTALLED,
    ).exists()


def is_module_enabled(company, module_key):
    """Check whether an installed module is enabled for a company."""
    return CompanyModule.objects.filter(
        company=company,
        module_key=module_key,
        status=CompanyModule.Status.INSTALLED,
        is_enabled=True,
    ).exists()
