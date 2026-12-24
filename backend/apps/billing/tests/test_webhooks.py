import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest.mock import patch

from django.db import close_old_connections
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.billing.models import (
    CompanyModuleSubscription,
    ModuleSubscriptionPrice,
    RazorpayWebhookEvent,
    SubscriptionPayment,
)
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership
from apps.plugin_manager.models import ModuleCatalog


@override_settings(
    RAZORPAY_KEY_ID="test-key",
    RAZORPAY_KEY_SECRET="test-secret",
    RAZORPAY_WEBHOOK_SECRET="test-webhook-secret",
)
class RazorpayWebhookTests(TransactionTestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="billing-admin@example.com",
            password="TestPassword123!",
        )
        self.company = Company.objects.create(
            name="Webhook Company",
            industry="Technology",
            business_email="webhook-company@example.com",
            phone="+911234567890",
            address_line_1="Test Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.ACTIVE,
        )
        CompanyMembership.objects.create(
            user=self.user,
            company=self.company,
            role=CompanyMembership.Role.OWNER,
            status=CompanyMembership.Status.ACTIVE,
        )
        self.module = ModuleCatalog.objects.create(
            key="hrms",
            name="HRMS",
            description="Human Resource Management System",
            version="1.0.0",
            status=ModuleCatalog.Status.AVAILABLE,
            is_registered=True,
            requires_subscription=True,
        )
        ModuleSubscriptionPrice.objects.create(
            module=self.module,
            monthly_price=Decimal("999.00"),
            yearly_price=Decimal("9999.00"),
            currency="INR",
        )

    def make_payment(self):
        subscription = CompanyModuleSubscription.objects.create(
            company=self.company,
            module=self.module,
            billing_cycle=CompanyModuleSubscription.BillingCycle.MONTHLY,
            price_amount=Decimal("999.00"),
            currency="INR",
            status=CompanyModuleSubscription.Status.PENDING,
            created_by=self.user,
        )
        payment = SubscriptionPayment.objects.create(
            subscription=subscription,
            amount=Decimal("999.00"),
            currency="INR",
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id="order_test_123",
        )
        return subscription, payment

    def post_event(self, event_type, event_id="evt_test_123", **payload):
        body = {
            "id": event_id,
            "event": event_type,
            "payload": payload,
        }
        raw_body = json.dumps(body, separators=(",", ":")).encode()
        signature = hmac.new(
            b"test-webhook-secret",
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return self.client.post(
            "/api/billing/webhook/",
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

    def payment_entity(self, payment_id="pay_test_123", order_id="order_test_123"):
        return {
            "entity": {
                "id": payment_id,
                "order_id": order_id,
                "amount": 99900,
                "currency": "INR",
            }
        }

    def test_valid_signature_captures_payment_and_activates_subscription(self):
        subscription, payment = self.make_payment()

        with patch("apps.billing.services.webhooks.install_company_module") as install:
            response = self.post_event(
                "payment.captured",
                payment=self.payment_entity(),
            )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(payment.status, SubscriptionPayment.Status.PAID)
        self.assertEqual(subscription.status, CompanyModuleSubscription.Status.ACTIVE)
        install.assert_called_once()

    def test_invalid_signature_is_rejected_before_processing(self):
        self.make_payment()
        response = self.client.post(
            "/api/billing/webhook/",
            data=b'{"id":"evt_invalid","event":"payment.captured"}',
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="invalid",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            RazorpayWebhookEvent.objects.filter(event_id="evt_invalid").exists()
        )

    def test_missing_signature_is_rejected(self):
        response = self.client.post(
            "/api/billing/webhook/",
            data=b'{"id":"evt_missing","event":"payment.captured"}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_duplicate_event_is_idempotent(self):
        subscription, payment = self.make_payment()

        with patch("apps.billing.services.webhooks.install_company_module") as install:
            first = self.post_event(
                "payment.captured",
                payment=self.payment_entity(),
            )
            second = self.post_event(
                "payment.captured",
                payment=self.payment_entity(),
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["status"], "duplicate")
        self.assertEqual(
            RazorpayWebhookEvent.objects.filter(event_id="evt_test_123").count(),
            1,
        )
        self.assertEqual(install.call_count, 1)
        payment.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(payment.status, SubscriptionPayment.Status.PAID)
        self.assertEqual(subscription.status, CompanyModuleSubscription.Status.ACTIVE)

    def test_concurrent_duplicate_processing_is_serialized(self):
        subscription, payment = self.make_payment()
        from apps.billing.services.webhooks import process_webhook_event

        payload = {
            "id": "evt_concurrent",
            "event": "payment.captured",
            "payload": {"payment": self.payment_entity()},
        }

        def process_once():
            close_old_connections()
            try:
                return process_webhook_event(
                    event_id=payload["id"],
                    event_type=payload["event"],
                    payload=payload,
                )
            finally:
                close_old_connections()

        with patch("apps.billing.services.webhooks.install_company_module"):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda _: process_once(), range(2)))

        self.assertCountEqual(results, ["processed", "duplicate"])
        self.assertEqual(
            RazorpayWebhookEvent.objects.filter(event_id="evt_concurrent").count(),
            1,
        )
        payment.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(payment.status, SubscriptionPayment.Status.PAID)
        self.assertEqual(subscription.status, CompanyModuleSubscription.Status.ACTIVE)

    def test_payment_failed_marks_pending_payment_failed(self):
        _, payment = self.make_payment()
        response = self.post_event(
            "payment.failed",
            payment=self.payment_entity(),
        )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, SubscriptionPayment.Status.FAILED)

    def test_authorized_payment_does_not_activate_subscription(self):
        subscription, payment = self.make_payment()
        response = self.post_event(
            "payment.authorized",
            payment=self.payment_entity(),
        )

        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(payment.status, SubscriptionPayment.Status.PENDING)
        self.assertEqual(subscription.status, CompanyModuleSubscription.Status.PENDING)

    def test_refund_events_update_only_processed_payment(self):
        subscription, payment = self.make_payment()
        with patch("apps.billing.services.webhooks.install_company_module"):
            self.post_event(
                "payment.captured",
                payment=self.payment_entity(),
            )

        refund = {
            "entity": {
                "id": "rfnd_test_123",
                "payment_id": "pay_test_123",
                "amount": 99900,
                "currency": "INR",
            }
        }
        created = self.post_event("refund.created", refund=refund)
        payment.refresh_from_db()
        self.assertEqual(created.status_code, 200)
        self.assertEqual(payment.status, SubscriptionPayment.Status.PAID)

        processed = self.post_event(
            "refund.processed",
            event_id="evt_refund_processed",
            refund=refund,
        )
        payment.refresh_from_db()
        self.assertEqual(processed.status_code, 200)
        self.assertEqual(payment.status, SubscriptionPayment.Status.REFUNDED)

        failed = self.post_event(
            "refund.failed",
            event_id="evt_refund_failed",
            refund=refund,
        )
        self.assertEqual(failed.status_code, 200)
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, CompanyModuleSubscription.Status.ACTIVE)

    def test_unknown_event_is_audited_and_ignored(self):
        response = self.post_event("customer.created")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ignored")
        self.assertEqual(
            RazorpayWebhookEvent.objects.get(event_id="evt_test_123").status,
            RazorpayWebhookEvent.Status.IGNORED,
        )

    def test_incorrect_order_relationship_is_rejected(self):
        self.make_payment()
        response = self.post_event(
            "payment.captured",
            payment=self.payment_entity(order_id="order_other"),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            RazorpayWebhookEvent.objects.get(event_id="evt_test_123").status,
            RazorpayWebhookEvent.Status.FAILED,
        )
