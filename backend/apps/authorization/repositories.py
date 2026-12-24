from django.db.models import Q

from apps.authorization.models import CompanyRole, Permission


def company_roles_with_permissions(company):
    return (
        CompanyRole.objects
        .filter(company=company)
        .prefetch_related("role_permissions__permission")
    )


def active_permissions_for_modules(enabled_modules, module_key=None):
    queryset = Permission.objects.filter(
        is_active=True,
    ).filter(
        ~Q(source=Permission.Source.PLUGIN)
        | Q(module_key__in=enabled_modules),
    ).order_by("module_key", "codename")

    if module_key:
        queryset = queryset.filter(
            module_key=module_key,
        )

    return queryset
