from django.utils import timezone

from apps.billing.models import CompanyModuleSubscription
from apps.company_modules.models import CompanyModule


class SubscriptionRequiredError(Exception):
    """Raised when a paid module has no valid subscription."""


class SubscriptionConfigurationError(Exception):
    """Raised when a paid module has incomplete billing configuration."""


def _subscription_is_valid(subscription, now):
    """A cancelled subscription remains valid until its paid period ends."""
    return (
        subscription.status in {
            CompanyModuleSubscription.Status.ACTIVE,
            CompanyModuleSubscription.Status.CANCELLED,
        }
        and subscription.starts_at is not None
        and subscription.expires_at is not None
        and subscription.starts_at <= now
        and subscription.expires_at > now
    )


def module_requires_subscription(module):
    """
    Determine whether a module requires a subscription.

    This is an explicit module configuration, not a price-based inference.
    """
    return module.requires_subscription


def has_active_subscription(company, module):
    """Check whether the company has a currently valid subscription."""

    now = timezone.now()

    return CompanyModuleSubscription.objects.filter(
        company=company,
        module=module,
        status__in=[
            CompanyModuleSubscription.Status.ACTIVE,
            CompanyModuleSubscription.Status.CANCELLED,
        ],
        starts_at__lte=now,
        expires_at__gt=now,
    ).exists()


def ensure_module_entitlement(company, module, installation=None, subscription=None):
    """Enforce the installation's entitlement, not today's global price mode."""

    if subscription is not None:
        now = timezone.now()
        if (
            subscription.company_id != company.id
            or subscription.module_id != module.id
            or not _subscription_is_valid(subscription, now)
        ):
            raise SubscriptionRequiredError(
                f"An active subscription is required to use {module.name}."
            )
        return

    if installation is not None:
        if installation.entitlement_type == CompanyModule.EntitlementType.FREE:
            return
        now = timezone.now()
        if not installation.entitlement_subscription_id:
            raise SubscriptionRequiredError(
                f"An active subscription is required to use {module.name}."
            )
        if not CompanyModuleSubscription.objects.filter(
            id=installation.entitlement_subscription_id,
            company=company,
            module=module,
            status__in=[
                CompanyModuleSubscription.Status.ACTIVE,
                CompanyModuleSubscription.Status.CANCELLED,
            ],
            starts_at__lte=now,
            expires_at__gt=now,
        ).exists():
            raise SubscriptionRequiredError(
                f"An active subscription is required to use {module.name}."
            )
        return

    if not module_requires_subscription(module):
        return

    if not has_active_subscription(company, module):
        raise SubscriptionRequiredError(
            f"An active subscription is required to use {module.name}."
        )
