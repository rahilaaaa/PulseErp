from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership
from apps.notifications import core_events
from apps.plugin_manager.models import ModuleCatalog
from apps.plugin_manager.services import sync_registered_plugins


def get_platform_admin_overview():
    company_stats = Company.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status="active")),
        pending=Count("id", filter=Q(status="pending")),
        suspended=Count("id", filter=Q(status="suspended")),
    )

    User = get_user_model()

    user_stats = User.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
    )

    active_memberships = CompanyMembership.objects.filter(
        status="active"
    ).count()

    installed_modules = CompanyModule.objects.filter(
        status="installed"
    ).count()

    return {
        "companies": company_stats,
        "users": user_stats,
        "active_memberships": active_memberships,
        "installed_modules": installed_modules,
    }


def get_platform_admin_modules():
    """
    Return global module catalog entries with company statistics.
    Includes planned modules that have no registered plugin code yet.
    """
    sync_registered_plugins()

    installation_stats = (
        CompanyModule.objects
        .values("module_key", "status")
        .annotate(company_count=Count("company_id"))
    )

    stats_by_module = {}

    for item in installation_stats:
        stats = stats_by_module.setdefault(
            item["module_key"],
            {
                "installed_companies": 0,
                "uninstalled_companies": 0,
            },
        )

        if item["status"] == CompanyModule.Status.INSTALLED:
            stats["installed_companies"] = item["company_count"]
        elif item["status"] == CompanyModule.Status.UNINSTALLED:
            stats["uninstalled_companies"] = item["company_count"]

    modules = []

    for catalog in ModuleCatalog.objects.all():
        modules.append({
            "key": catalog.key,
            "name": catalog.name,
            "version": catalog.version,
            "description": catalog.description,
            "status": catalog.status,
            "is_registered": catalog.is_registered,
            "installed_companies": stats_by_module.get(
                catalog.key, {}
            ).get("installed_companies", 0),
            "uninstalled_companies": stats_by_module.get(
                catalog.key, {}
            ).get("uninstalled_companies", 0),
        })

    return modules


def set_company_status(company, *, status, actor):
    company.status = status
    company.updated_at = timezone.now()
    with transaction.atomic():
        company.save(update_fields=["status", "updated_at"])
        core_events.company_status_changed(company, actor=actor)
