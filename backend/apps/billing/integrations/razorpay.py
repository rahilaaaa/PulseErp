
from decimal import Decimal
import hmac
import hashlib
import logging
import os

import razorpay
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


logger = logging.getLogger(__name__)


class RazorpayGateway:
    """Adapter for Razorpay payment operations."""

    def __init__(self):
        key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
        key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")
        settings_module = os.environ.get("DJANGO_SETTINGS_MODULE") or getattr(
            settings,
            "SETTINGS_MODULE",
            "<unknown>",
        )
        credentials_match_settings = (
            key_id == getattr(settings, "RAZORPAY_KEY_ID", "")
            and key_secret == getattr(settings, "RAZORPAY_KEY_SECRET", "")
        )
        process_environment_matches_settings = (
            os.environ.get("RAZORPAY_KEY_ID") == key_id
            and os.environ.get("RAZORPAY_KEY_SECRET") == key_secret
        )

        logger.info(
            "Razorpay gateway initialization: pid=%s settings_module=%s "
            "key_id=%s secret_present=%s secret_length=%s "
            "credentials_match_settings=%s "
            "process_environment_matches_settings=%s",
            os.getpid(),
            settings_module,
            key_id,
            bool(key_secret),
            len(key_secret),
            credentials_match_settings,
            process_environment_matches_settings,
        )

        if not key_id or not key_secret:
            raise ImproperlyConfigured(
                "Razorpay API credentials are not configured."
            )

        self.key_id = key_id
        self.client = razorpay.Client(
            auth=(key_id, key_secret)
        )

    @staticmethod
    def to_paise(amount):
        """Convert INR Decimal amount to integer paise."""

        amount = Decimal(str(amount))

        if amount < 0:
            raise ValueError("Payment amount cannot be negative.")

        paise = amount * 100

        if paise != paise.to_integral_value():
            raise ValueError(
                "Payment amount cannot have more than two decimal places."
            )

        return int(paise)

    def create_order(self, payment):
        """Create a Razorpay order for an existing pending payment."""

        amount_paise = self.to_paise(payment.amount)

        if amount_paise <= 0:
            raise ValueError("Payment amount must be greater than zero.")

        if payment.currency != "INR":
            raise ValueError("Only INR payments are currently supported.")

        return self.client.order.create({
            "amount": amount_paise,
            "currency": payment.currency,
            "receipt": str(payment.reference),
            "notes": {
                "payment_reference": str(payment.reference),
                "subscription_id": str(payment.subscription_id),
            },
        })

    def fetch_order(self, order_id):
        """Fetch an existing order using the currently configured account."""

        return self.client.order.fetch(order_id)

    def verify_payment_signature(
        self,
        order_id,
        payment_id,
        signature,
    ):
        """Verify Razorpay Checkout's payment signature."""

        self.client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        })

    @staticmethod
    def verify_webhook_signature(raw_body, signature):
        """Verify the webhook using the original raw request body."""

        webhook_secret = getattr(
            settings,
            "RAZORPAY_WEBHOOK_SECRET",
            "",
        )

        if not webhook_secret:
            raise ImproperlyConfigured(
                "Razorpay webhook secret is not configured."
            )

        expected_signature = hmac.new(
            webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected_signature, signature):
            raise ValueError("Invalid Razorpay webhook signature.")
