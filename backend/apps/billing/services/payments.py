
import logging
import re

from django.db import transaction
from django.utils import timezone

from apps.billing.integrations.razorpay import RazorpayGateway
from apps.billing.models import (
    CompanyModuleSubscription,
    SubscriptionPayment,
)
from apps.billing.services.subscriptions import (
    SubscriptionError,
    activate_subscription,
    renew_subscription,
)
from django.core.exceptions import (
    PermissionDenied as DjangoPermissionDenied,
    ValidationError as DjangoValidationError,
)

from apps.company_modules.services.lifecycle import install_company_module
from apps.billing.services.notifications import record_subscription_notification


logger = logging.getLogger(__name__)


def _safe_gateway_error_details(exc):
    """Return diagnostic gateway details without logging secrets or IDs."""

    message = str(exc)
    message = re.sub(
        r"(?i)(key_secret|password|authorization|token|signature|payment_id|order_id|subscription_id)"
        r"\s*[:=]\s*[^,\s}]+",
        r"\1=<redacted>",
        message,
    )

    return {
        "exception_type": type(exc).__name__,
        "status_code": getattr(exc, "status_code", None),
        "error_code": getattr(exc, "code", None),
        "description": message[:500],
    }


class PaymentError(Exception):
    """Raised when a payment operation fails."""


@transaction.atomic
def create_payment_order(subscription_id, payment_kind=None):
    """
    Create a Razorpay order for a pending subscription.

    The amount always comes from the backend subscription record.
    """

    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .get(pk=subscription_id)
    )

    if payment_kind is None:
        payment_kind = SubscriptionPayment.Kind.INITIAL
        if subscription.status in {
            CompanyModuleSubscription.Status.ACTIVE,
            CompanyModuleSubscription.Status.EXPIRED,
        }:
            payment_kind = SubscriptionPayment.Kind.RENEWAL

    if payment_kind == SubscriptionPayment.Kind.INITIAL and subscription.status != CompanyModuleSubscription.Status.PENDING:
        raise PaymentError("Only pending subscriptions can receive initial payments.")
    if payment_kind == SubscriptionPayment.Kind.RENEWAL and subscription.status not in {
        CompanyModuleSubscription.Status.ACTIVE,
        CompanyModuleSubscription.Status.EXPIRED,
    }:
        raise PaymentError("Only active or expired subscriptions can be renewed.")

    if subscription.currency != "INR":
        raise PaymentError("Only INR payments are supported.")

    try:
        gateway = RazorpayGateway()
    except Exception as exc:
        logger.exception(
            "Razorpay gateway initialization failed: %s",
            _safe_gateway_error_details(exc),
        )
        raise PaymentError(
            "Unable to create the Razorpay payment order."
        ) from exc

    # Reuse an existing Razorpay order only after validating it against the
    # currently configured Razorpay account. This prevents a stale order from
    # being paired with a new key_id after credentials or accounts change.
    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .filter(
            subscription=subscription,
            kind=payment_kind,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id__isnull=False,
        )
        .first()
    )

    if payment:
        try:
            existing_order = gateway.fetch_order(payment.gateway_order_id)
        except Exception as exc:
            logger.warning(
                "Existing Razorpay order could not be validated; creating a new order: %s",
                _safe_gateway_error_details(exc),
            )
        else:
            if existing_order.get("status") == "paid":
                raise PaymentError(
                    "The existing Razorpay order is already paid."
                )

            if (
                existing_order.get("amount") == gateway.to_paise(payment.amount)
                and existing_order.get("currency") == payment.currency
            ):
                return payment

            logger.warning(
                "Existing Razorpay order details do not match the local payment; creating a new order."
            )

        payment.gateway_order_id = None
        payment.save(update_fields=["gateway_order_id", "updated_at"])

    # Reuse an incomplete pending payment record if possible.
    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .filter(
            subscription=subscription,
            kind=payment_kind,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id__isnull=True,
        )
        .first()
    )

    if payment is None:
        payment = SubscriptionPayment.objects.create(
            subscription=subscription,
            kind=payment_kind,
            amount=subscription.price_amount,
            currency=subscription.currency,
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
        )

    if payment.amount != subscription.price_amount:
        raise PaymentError("Payment amount does not match subscription price.")

    try:
        order = gateway.create_order(payment)
        expected_amount = gateway.to_paise(payment.amount)

        order_id = order.get("id")

        if not order_id:
            raise PaymentError("Razorpay did not return an order ID.")

        if (
            order.get("amount") != expected_amount
            or order.get("currency") != payment.currency
        ):
            raise PaymentError("Razorpay order details do not match the payment.")
    except Exception as exc:
        if isinstance(exc, PaymentError):
            logger.warning(
                "Razorpay payment order validation failed: %s",
                _safe_gateway_error_details(exc),
            )
            raise

        logger.exception(
            "Razorpay payment order creation failed: %s",
            _safe_gateway_error_details(exc),
        )
        raise PaymentError(
            "Unable to create the Razorpay payment order."
        ) from exc

    payment.gateway_order_id = order_id
    payment.save(update_fields=["gateway_order_id", "updated_at"])

    return payment


@transaction.atomic
def create_renewal_payment_order(subscription_id, billing_cycle=None):
    subscription = (
        CompanyModuleSubscription.objects
        .select_for_update()
        .select_related("module")
        .get(pk=subscription_id)
    )
    if billing_cycle and billing_cycle != subscription.billing_cycle:
        raise PaymentError("Renewal billing cycle must match the subscription.")
    return create_payment_order(subscription.id, SubscriptionPayment.Kind.RENEWAL)


@transaction.atomic
def verify_payment(
    payment_reference,
    order_id,
    payment_id,
    signature,
    user,
):
    """
    Verify Razorpay Checkout payment and activate the subscription.

    Call only from a backend endpoint receiving payment details.
    """

    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .select_related("subscription")
        .get(reference=payment_reference)
    )

    # Make repeated successful verification requests idempotent.
    if payment.status == SubscriptionPayment.Status.PAID:
        if (
            payment.gateway_order_id == order_id
            and payment.gateway_payment_id == payment_id
        ):
            return payment.subscription

        raise PaymentError(
            "This payment was already completed with different details."
        )

    if payment.status not in {
        SubscriptionPayment.Status.PENDING,
        SubscriptionPayment.Status.FAILED,
    }:
        raise PaymentError("This payment is not pending.")

    if payment.gateway != "razorpay":
        raise PaymentError("Unexpected payment gateway.")

    if not payment.gateway_order_id:
        raise PaymentError("No Razorpay order exists for this payment.")

    if payment.gateway_order_id != order_id:
        raise PaymentError("Payment order ID does not match.")

    gateway = RazorpayGateway()

    try:
        gateway.verify_payment_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
        )
    except Exception as exc:
        raise PaymentError("Razorpay payment signature is invalid.") from exc

    payment.status = SubscriptionPayment.Status.PAID
    payment.gateway_payment_id = payment_id
    payment.paid_at = timezone.now()

    payment.save(
        update_fields=[
            "status",
            "gateway_payment_id",
            "paid_at",
            "updated_at",
        ]
    )

    try:
        if payment.kind == SubscriptionPayment.Kind.RENEWAL:
            subscription = renew_subscription(payment.subscription)
        else:
            subscription = activate_subscription(payment.subscription)

        install_company_module(
            company=subscription.company,
            user=user,
            module_key=subscription.module.key,
            subscription=subscription,
        )

    except (
        SubscriptionError,
        DjangoValidationError,
        DjangoPermissionDenied,
    ) as exc:
        raise PaymentError(
            "Payment was verified, but subscription activation or "
            "module installation failed. Please contact support."
        ) from exc

    record_subscription_notification(
        subscription,
        "renewal_success" if payment.kind == SubscriptionPayment.Kind.RENEWAL else "payment_success",
        f"{payment.kind}_success:{payment.reference}",
        {"payment_reference": str(payment.reference)},
    )

    return subscription
