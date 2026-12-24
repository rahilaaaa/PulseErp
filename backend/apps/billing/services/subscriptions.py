
from calendar import monthrange

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.billing.models import (
    CompanyModuleSubscription,
    ModuleSubscriptionPrice,
)
from apps.plugin_manager.models import ModuleCatalog
from apps.billing.services.notifications import record_subscription_notification


class SubscriptionError(Exception):
    """Raised when a subscription operation is invalid."""


def add_billing_period(value, billing_cycle):
    """Add one calendar month or year, retaining a valid calendar date."""
    if billing_cycle == CompanyModuleSubscription.BillingCycle.MONTHLY:
        month_index = value.month - 1 + 1
        year = value.year + month_index // 12
        month = month_index % 12 + 1
        day = min(value.day, monthrange(year, month)[1])
        return value.replace(year=year, month=month, day=day)

    if billing_cycle == CompanyModuleSubscription.BillingCycle.YEARLY:
        year = value.year + 1
        day = min(value.day, monthrange(year, value.month)[1])
        return value.replace(year=year, day=day)

    raise SubscriptionError("Invalid billing cycle.")


def _get_subscription_price(module, billing_cycle):
    price = ModuleSubscriptionPrice.objects.filter(
        module=module,
    ).first()

    if price is None:
        raise SubscriptionError(
            f"Pricing is not configured for {module.name}."
        )

    if billing_cycle == CompanyModuleSubscription.BillingCycle.MONTHLY:
        return price.monthly_price, price.currency

    if billing_cycle == CompanyModuleSubscription.BillingCycle.YEARLY:
        return price.yearly_price, price.currency

    raise SubscriptionError("Invalid billing cycle.")


@transaction.atomic
def create_pending_subscription(
    company,
    module_key,
    billing_cycle,
    user=None,
):
    """
    Create a pending subscription using trusted backend pricing.

    Does not activate or install the module.
    """

    module = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(
            key=module_key,
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
        )
        .first()
    )

    if module is None:
        raise SubscriptionError(
            "This module is currently unavailable for subscription."
        )

    existing_active = (
        CompanyModuleSubscription.objects
        .filter(
            company=company,
            module=module,
            status__in=[
                CompanyModuleSubscription.Status.ACTIVE,
                CompanyModuleSubscription.Status.CANCELLED,
            ],
        )
        .exists()
    )

    if existing_active:
        raise SubscriptionError(
            "Your company already has an active subscription for this module."
        )

    amount, currency = _get_subscription_price(
        module,
        billing_cycle,
    )

    return CompanyModuleSubscription.objects.create(
        company=company,
        module=module,
        billing_cycle=billing_cycle,
        price_amount=amount,
        currency=currency,
        status=CompanyModuleSubscription.Status.PENDING,
        created_by=user,
    )


@transaction.atomic
def activate_subscription(subscription):
    """
    Activate a subscription after trusted payment verification.

    IMPORTANT:
    Only call this service from a verified payment workflow.
    Never call it directly from a frontend success redirect.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription.pk)
    )

    if subscription.status == CompanyModuleSubscription.Status.ACTIVE:
        return subscription

    if subscription.status != CompanyModuleSubscription.Status.PENDING:
        raise SubscriptionError(
            "Only pending subscriptions can be activated."
        )

    another_active = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .filter(
            company=subscription.company,
            module=subscription.module,
            status=CompanyModuleSubscription.Status.ACTIVE,
        )
        .exclude(pk=subscription.pk)
        .exists()
    )

    if another_active:
        raise SubscriptionError(
            "An active subscription already exists for this module."
        )

    now = timezone.now()

    expires_at = add_billing_period(now, subscription.billing_cycle)

    subscription.status = CompanyModuleSubscription.Status.ACTIVE
    subscription.starts_at = now
    subscription.expires_at = expires_at

    subscription.save(
        update_fields=[
            "status",
            "starts_at",
            "expires_at",
            "updated_at",
        ]
    )

    return subscription


@transaction.atomic
def renew_subscription(subscription):
    """Extend access from the later of now or the current expiry."""
    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription.pk)
    )

    if subscription.status == CompanyModuleSubscription.Status.CANCELLED:
        raise SubscriptionError("Cancelled subscriptions cannot be renewed.")

    if subscription.status not in {
        CompanyModuleSubscription.Status.ACTIVE,
        CompanyModuleSubscription.Status.EXPIRED,
    }:
        raise SubscriptionError("Only active or expired subscriptions can be renewed.")

    now = timezone.now()
    start = max(now, subscription.expires_at or now)
    subscription.starts_at = subscription.starts_at or now
    subscription.expires_at = add_billing_period(start, subscription.billing_cycle)
    subscription.status = CompanyModuleSubscription.Status.ACTIVE
    subscription.cancelled_at = None
    subscription.save(update_fields=[
        "status", "starts_at", "expires_at", "cancelled_at", "updated_at",
    ])
    from apps.company_modules.models import CompanyModule
    CompanyModule.objects.filter(
        company_id=subscription.company_id,
        module_key=subscription.module.key,
        entitlement_subscription_id=subscription.id,
    ).update(entitlement_expires_at=subscription.expires_at, updated_at=now)
    return subscription


@transaction.atomic
def expire_due_subscriptions(now=None):
    """Expire due subscriptions and disable only their paid installation."""
    from apps.company_modules.models import CompanyModule

    now = now or timezone.now()
    subscriptions = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .filter(
            status__in=[
                CompanyModuleSubscription.Status.ACTIVE,
                CompanyModuleSubscription.Status.CANCELLED,
            ],
            expires_at__lte=now,
        )
    )
    expired = []
    for subscription in subscriptions:
        subscription.status = CompanyModuleSubscription.Status.EXPIRED
        subscription.save(update_fields=["status", "updated_at"])
        record_subscription_notification(
            subscription,
            "expired",
            f"expired:{subscription.id}:{subscription.expires_at.isoformat()}",
        )
        CompanyModule.objects.filter(
            company_id=subscription.company_id,
            module_key=subscription.module.key,
            entitlement_subscription_id=subscription.id,
        ).update(is_enabled=False, updated_at=now)
        expired.append(subscription.id)
    return expired


@transaction.atomic
def cancel_subscription(subscription):
    """
    Cancel a subscription.

    Cancellation prevents renewal. This implementation does not
    automatically revoke access before the paid period expires.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription.pk)
    )

    if subscription.status == CompanyModuleSubscription.Status.CANCELLED:
        return subscription

    if subscription.status not in {
        CompanyModuleSubscription.Status.ACTIVE,
        CompanyModuleSubscription.Status.PENDING,
    }:
        raise SubscriptionError(
            "This subscription cannot be cancelled."
        )

    subscription.status = CompanyModuleSubscription.Status.CANCELLED
    subscription.cancelled_at = timezone.now()

    subscription.save(
        update_fields=[
            "status",
            "cancelled_at",
            "updated_at",
        ]
    )

    record_subscription_notification(
        subscription,
        "cancelled",
        f"cancelled:{subscription.id}:{subscription.cancelled_at.isoformat()}",
    )

    return subscription


def get_company_subscriptions(company):
    """Return subscription history for a company."""

    return (
        CompanyModuleSubscription.objects
        .filter(company=company)
        .select_related("module")
        .prefetch_related("payments")
        .order_by("-created_at")
    )
