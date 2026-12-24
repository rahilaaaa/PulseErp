from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.billing.models import (
    CompanyModuleSubscription,
    RazorpayWebhookEvent,
    SubscriptionPayment,
)
from apps.billing.services.subscriptions import (
    SubscriptionError,
    activate_subscription,
    renew_subscription,
)
from apps.billing.services.notifications import record_subscription_notification
from apps.company_modules.services.lifecycle import install_company_module


SUPPORTED_EVENTS = {
    "payment.authorized",
    "payment.captured",
    "payment.failed",
    "order.paid",
    "refund.created",
    "refund.processed",
    "refund.failed",
}


class WebhookProcessingError(Exception):
    """Raised when a signed Razorpay event cannot be safely applied."""


def _entity(payload, resource):
    return (
        payload.get("payload", {})
        .get(resource, {})
        .get("entity", {})
    )


def _payment_entity(payload):
    return _entity(payload, "payment")


def _get_local_payment(order_id, payment_id=None):
    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .select_related("subscription__company", "subscription__module")
        .filter(gateway="razorpay", gateway_order_id=order_id)
        .first()
    )

    if payment is None:
        raise WebhookProcessingError("No local payment matches this order.")

    if payment_id:
        conflicting = (
            SubscriptionPayment.objects
            .select_for_update()
            .filter(gateway_payment_id=payment_id)
            .exclude(pk=payment.pk)
            .exists()
        )
        if conflicting or (
            payment.gateway_payment_id
            and payment.gateway_payment_id != payment_id
        ):
            raise WebhookProcessingError(
                "The Razorpay payment does not match the local payment."
            )

    return payment


def _validate_payment_details(payment, entity):
    try:
        event_amount = int(entity["amount"])
        local_amount = int(Decimal(str(payment.amount)) * 100)
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise WebhookProcessingError(
            "The webhook payment amount is invalid."
        ) from exc

    if event_amount != local_amount:
        raise WebhookProcessingError(
            "The webhook payment amount does not match the local payment."
        )

    if entity.get("currency") != payment.currency:
        raise WebhookProcessingError(
            "The webhook payment currency does not match the local payment."
        )


def _activate_paid_payment(payment):
    if payment.status == SubscriptionPayment.Status.PAID:
        return

    if payment.status not in {
        SubscriptionPayment.Status.PENDING,
        SubscriptionPayment.Status.FAILED,
    }:
        raise WebhookProcessingError("The local payment is not awaiting capture.")

    if payment.kind == SubscriptionPayment.Kind.RENEWAL:
        subscription = renew_subscription(payment.subscription)
    else:
        subscription = activate_subscription(payment.subscription)

    if subscription.created_by_id is None:
        raise WebhookProcessingError(
            "The subscription has no billing administrator for installation."
        )

    try:
        install_company_module(
            company=subscription.company,
            user=subscription.created_by,
            module_key=subscription.module.key,
            subscription=subscription,
        )
    except Exception as exc:
        raise WebhookProcessingError(
            "Subscription activation or module installation failed."
        ) from exc

    payment.status = SubscriptionPayment.Status.PAID
    payment.paid_at = timezone.now()
    payment.save(update_fields=["status", "paid_at", "updated_at"])


def _handle_payment_event(event_type, payload):
    entity = _payment_entity(payload)
    order_id = entity.get("order_id")
    payment_id = entity.get("id")

    if not order_id or not payment_id:
        raise WebhookProcessingError("The webhook payment is incomplete.")

    payment = _get_local_payment(order_id, payment_id)
    _validate_payment_details(payment, entity)

    if payment.gateway_payment_id is None:
        payment.gateway_payment_id = payment_id
        payment.save(update_fields=["gateway_payment_id", "updated_at"])

    if event_type == "payment.failed":
        if payment.status == SubscriptionPayment.Status.PENDING:
            payment.status = SubscriptionPayment.Status.FAILED
            payment.save(update_fields=["status", "updated_at"])
            record_subscription_notification(
                payment.subscription,
                "payment_failure",
                f"payment_failure:{payment.reference}",
                {"payment_reference": str(payment.reference)},
            )
        return

    if event_type == "payment.captured":
        _activate_paid_payment(payment)
    # payment.authorized is intentionally recorded but does not activate access.


def _handle_order_paid(payload):
    order = _entity(payload, "order")
    payment = _payment_entity(payload)
    order_id = order.get("id") or payment.get("order_id")
    payment_id = payment.get("id")

    if not order_id or not payment_id:
        raise WebhookProcessingError("The webhook order is incomplete.")

    local_payment = _get_local_payment(order_id, payment_id)
    _validate_payment_details(local_payment, payment)
    _activate_paid_payment(local_payment)


def _handle_refund_event(event_type, payload):
    refund = _entity(payload, "refund")
    payment_id = refund.get("payment_id")

    if not payment_id:
        raise WebhookProcessingError("The webhook refund is incomplete.")

    payment = (
        SubscriptionPayment.objects
        .select_for_update()
        .select_related("subscription")
        .filter(
            gateway="razorpay",
            gateway_payment_id=payment_id,
        )
        .first()
    )

    if payment is None:
        raise WebhookProcessingError("No local payment matches this refund.")

    if refund.get("currency") != payment.currency:
        raise WebhookProcessingError(
            "The webhook refund currency does not match the local payment."
        )

    try:
        refund_amount = int(refund["amount"])
        payment_amount = int(Decimal(str(payment.amount)) * 100)
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise WebhookProcessingError("The webhook refund amount is invalid.") from exc

    if refund_amount <= 0 or refund_amount > payment_amount:
        raise WebhookProcessingError(
            "The webhook refund amount is invalid for the local payment."
        )

    if event_type == "refund.processed":
        payment.status = SubscriptionPayment.Status.REFUNDED
        payment.save(update_fields=["status", "updated_at"])


def _process_event(event_type, payload):
    if event_type in {
        "payment.authorized",
        "payment.captured",
        "payment.failed",
    }:
        _handle_payment_event(event_type, payload)
    elif event_type == "order.paid":
        _handle_order_paid(payload)
    elif event_type.startswith("refund."):
        _handle_refund_event(event_type, payload)


@transaction.atomic
def process_webhook_event(event_id, event_type, payload):
    try:
        with transaction.atomic():
            event = RazorpayWebhookEvent.objects.create(
                event_id=event_id,
                event_type=event_type,
                payload=payload,
                status=RazorpayWebhookEvent.Status.RECEIVED,
            )
        created = True
    except IntegrityError:
        event = RazorpayWebhookEvent.objects.select_for_update().get(
            event_id=event_id,
        )
        created = False

    if not created:
        if event.status == RazorpayWebhookEvent.Status.PROCESSED:
            return "duplicate"
        if event.status == RazorpayWebhookEvent.Status.IGNORED:
            return "duplicate"
        if event.status == RazorpayWebhookEvent.Status.FAILED:
            return "duplicate"

        event.event_type = event_type
        event.payload = payload

    event.status = RazorpayWebhookEvent.Status.PROCESSING
    event.error = ""
    event.save(update_fields=["event_type", "payload", "status", "error", "updated_at"])

    if event_type not in SUPPORTED_EVENTS:
        event.status = RazorpayWebhookEvent.Status.IGNORED
        event.processed_at = timezone.now()
        event.save(update_fields=["status", "processed_at", "updated_at"])
        return "ignored"

    try:
        _process_event(event_type, payload)
    except WebhookProcessingError as exc:
        event.status = RazorpayWebhookEvent.Status.FAILED
        event.error = str(exc)
        event.processed_at = timezone.now()
        event.save(update_fields=["status", "error", "processed_at", "updated_at"])
        from apps.notifications import core_events

        core_events.webhook_failed(event)
        return "failed"

    event.status = RazorpayWebhookEvent.Status.PROCESSED
    event.processed_at = timezone.now()
    event.save(update_fields=["status", "processed_at", "updated_at"])
    return "processed"
