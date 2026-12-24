from django.db.models import Count, Q

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule


def get_platform_admin_companies_queryset():
    return Company.objects.annotate(
        active_memberships_count=Count(
            "memberships",
            filter=Q(memberships__status="active"),
            distinct=True,
        ),
        pending_memberships_count=Count(
            "memberships",
            filter=Q(memberships__status="pending"),
            distinct=True,
        ),
        installed_modules_count=Count(
            "installed_modules",
            filter=Q(installed_modules__status="installed"),
            distinct=True,
        ),
    )


def companies_with_module_installed(*, module_key):
    return (
        CompanyModule.objects
        .filter(
            module_key=module_key,
            status=CompanyModule.Status.INSTALLED,
        )
        .select_related("company")
        .order_by("company__name", "company_id")
    )
