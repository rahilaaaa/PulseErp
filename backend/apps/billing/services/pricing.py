from django.db import transaction
from decimal import Decimal

from rest_framework.exceptions import ValidationError

from apps.billing.models import (
    CompanyModuleSubscription,
    ModuleSubscriptionPrice,
    SubscriptionPayment,
)
from apps.plugin_manager.models import ModuleCatalog


def validate_paid_module_checkout(module_key, billing_cycle):
    """
    Validate the Platform Admin's free/paid decision and selected price.

    This validation happens before calling create_pending_subscription().
    The subscription service remains unchanged.
    """
    module = ModuleCatalog.objects.filter(
        key=module_key,
        is_registered=True,
        status=ModuleCatalog.Status.AVAILABLE,
    ).first()

    if module is None:
        raise ValidationError({
            "module_key": "This module is unavailable."
        })

    if not module.requires_subscription:
        raise ValidationError({
            "module_key": "This module is free and does not require a subscription."
        })

    price = getattr(module, "subscription_price", None)

    if price is None:
        raise ValidationError({
            "detail": "Subscription pricing has not been configured for this module."
        })

    if billing_cycle == CompanyModuleSubscription.BillingCycle.MONTHLY:
        selected_price = price.monthly_price
    elif billing_cycle == CompanyModuleSubscription.BillingCycle.YEARLY:
        selected_price = price.yearly_price
    else:
        raise ValidationError({
            "billing_cycle": "Invalid billing cycle."
        })

    if selected_price <= 0:
        raise ValidationError({
            "billing_cycle": (
                f"The {billing_cycle} price for this module must be greater than zero."
            )
        })


def get_module_subscription_pricing():
    modules = (
        ModuleCatalog.objects
        .select_related("subscription_price")
        .order_by("name")
    )

    results = []

    for module in modules:
        price = getattr(module, "subscription_price", None)

        results.append({
            "module_key": module.key,
            "module_name": module.name,
            "module_status": module.status,
            "requires_subscription": module.requires_subscription,
            "monthly_price": price.monthly_price if price else None,
            "yearly_price": price.yearly_price if price else None,
            "currency": price.currency if price else "INR",
        })

    return results


@transaction.atomic
def update_module_subscription_pricing(
    module_key,
    requires_subscription,
    monthly_price,
    yearly_price,
    user=None,
):
    module = (
        ModuleCatalog.objects
        .select_for_update()
        .filter(key=module_key)
        .first()
    )

    if module is None:
        raise ModuleCatalog.DoesNotExist("Module not found.")

    module.requires_subscription = requires_subscription
    module.save(update_fields=["requires_subscription", "updated_at"])

    price = ModuleSubscriptionPrice.objects.filter(module=module).first()

    # Pricing mode is authoritative. When a module is made free, preserve the
    # last configured prices for historical/audit purposes and for a future
    # return to Paid; access and checkout use requires_subscription only.
    if price is None:
        price = ModuleSubscriptionPrice.objects.create(
            module=module,
            monthly_price=(monthly_price if monthly_price is not None else Decimal("0")),
            yearly_price=(yearly_price if yearly_price is not None else Decimal("0")),
            currency=ModuleSubscriptionPrice.Currency.INR,
        )
    elif requires_subscription:
        price.monthly_price = monthly_price
        price.yearly_price = yearly_price
        price.currency = ModuleSubscriptionPrice.Currency.INR
        price.save(update_fields=["monthly_price", "yearly_price", "currency", "updated_at"])

    return price


def _latest_payment_for_subscription(subscription):
    return subscription.payments.order_by("-created_at").first()


def get_platform_admin_billing_overview():
    pricing = get_module_subscription_pricing()
    subscriptions = (
        CompanyModuleSubscription.objects
        .select_related("company", "module")
        .prefetch_related("payments")
        .order_by( "-created_at", "-pk")
    )

    # Keep the admin summary concise: one current/latest subscription per
    # company and module, while retaining historical records in the database.
    latest_by_company_module = {}
    for subscription in subscriptions:
        key = (subscription.company_id, subscription.module_id)
        latest_by_company_module.setdefault(key, subscription)

    subscription_rows = []
    for subscription in latest_by_company_module.values():
        payment = _latest_payment_for_subscription(subscription)
        subscription_rows.append({
            "id": subscription.id,
            "company_id": subscription.company_id,
            "company_name": subscription.company.name,
            "module_key": subscription.module.key,
            "module_name": subscription.module.name,
            "billing_cycle": subscription.billing_cycle,
            "amount": subscription.price_amount,
            "currency": subscription.currency,
            "subscription_status": subscription.status,
            "payment_status": payment.status if payment else "not_applicable",
            "expires_at": subscription.expires_at,
        })

    return {
        "total_paid_modules": sum(1 for item in pricing if item["requires_subscription"]),
        "total_free_modules": sum(1 for item in pricing if not item["requires_subscription"]),
        "active_subscriptions": sum(
            1 for item in subscription_rows if item["subscription_status"] == "active"
        ),
        "pending_payments": sum(
            1 for item in subscription_rows if item["payment_status"] == SubscriptionPayment.Status.PENDING
        ),
        "subscriptions": subscription_rows,
    }
