from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.billing.models import CompanyModuleSubscription, SubscriptionPayment
from apps.billing.services.payments import PaymentError, create_payment_order
from apps.billing.integrations.razorpay import RazorpayGateway
from apps.companies.models import Company
from apps.plugin_manager.models import ModuleCatalog


class CreatePaymentOrderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="payment-admin@example.com",
            password="TestPassword123!",
        )
        self.company = Company.objects.create(
            name="Payment Company",
            industry="Technology",
            business_email="payment-company@example.com",
            phone="+911234567890",
            address_line_1="Test Street",
            city="Kannur",
            state="Kerala",
            postal_code="670001",
            country="India",
            status=Company.Status.ACTIVE,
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
        self.subscription = CompanyModuleSubscription.objects.create(
            company=self.company,
            module=self.module,
            billing_cycle=CompanyModuleSubscription.BillingCycle.MONTHLY,
            price_amount=Decimal("499.00"),
            currency="INR",
            status=CompanyModuleSubscription.Status.PENDING,
            created_by=self.user,
        )

    def test_missing_gateway_configuration_is_logged_and_wrapped(self):
        with patch(
            "apps.billing.services.payments.RazorpayGateway",
            side_effect=ImproperlyConfigured("credentials are missing"),
        ):
            with self.assertLogs(
                "apps.billing.services.payments",
                level="ERROR",
            ) as logs:
                with self.assertRaises(PaymentError) as raised:
                    create_payment_order(self.subscription.id)

        self.assertEqual(
            str(raised.exception),
            "Unable to create the Razorpay payment order.",
        )
        self.assertIn("ImproperlyConfigured", logs.output[0])
        self.assertNotIn("test-secret", logs.output[0])
        self.assertFalse(SubscriptionPayment.objects.exists())

    def test_gateway_order_creation_failure_is_logged_and_wrapped(self):
        gateway = Mock()
        gateway.create_order.side_effect = RuntimeError(
            "Razorpay rejected request: invalid amount"
        )

        with patch(
            "apps.billing.services.payments.RazorpayGateway",
            return_value=gateway,
        ):
            with self.assertLogs(
                "apps.billing.services.payments",
                level="ERROR",
            ) as logs:
                with self.assertRaises(PaymentError) as raised:
                    create_payment_order(self.subscription.id)

        self.assertEqual(
            str(raised.exception),
            "Unable to create the Razorpay payment order.",
        )
        self.assertIn("RuntimeError", logs.output[0])
        self.assertIn("invalid amount", logs.output[0])
        self.assertFalse(SubscriptionPayment.objects.exists())

    def test_gateway_order_amount_is_converted_to_paise(self):
        gateway = Mock()
        gateway.to_paise.return_value = 49900
        gateway.create_order.return_value = {
            "id": "order_test_123",
            "amount": 49900,
            "currency": "INR",
        }

        with patch(
            "apps.billing.services.payments.RazorpayGateway",
            return_value=gateway,
        ):
            payment = create_payment_order(self.subscription.id)

        self.assertEqual(payment.gateway_order_id, "order_test_123")
        gateway.to_paise.assert_called()

    def test_existing_order_is_validated_before_reuse(self):
        payment = SubscriptionPayment.objects.create(
            subscription=self.subscription,
            amount=Decimal("499.00"),
            currency="INR",
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id="order_existing",
        )
        gateway = Mock()
        gateway.fetch_order.return_value = {
            "status": "created",
            "amount": 49900,
            "currency": "INR",
        }
        gateway.to_paise.return_value = 49900

        with patch(
            "apps.billing.services.payments.RazorpayGateway",
            return_value=gateway,
        ):
            result = create_payment_order(self.subscription.id)

        self.assertEqual(result.pk, payment.pk)
        gateway.create_order.assert_not_called()

    def test_stale_existing_order_is_replaced(self):
        payment = SubscriptionPayment.objects.create(
            subscription=self.subscription,
            amount=Decimal("499.00"),
            currency="INR",
            status=SubscriptionPayment.Status.PENDING,
            gateway="razorpay",
            gateway_order_id="order_from_old_account",
        )
        gateway = Mock()
        gateway.fetch_order.side_effect = RuntimeError("order not found")
        gateway.to_paise.return_value = 49900
        gateway.create_order.return_value = {
            "id": "order_current_account",
            "amount": 49900,
            "currency": "INR",
        }

        with patch(
            "apps.billing.services.payments.RazorpayGateway",
            return_value=gateway,
        ):
            result = create_payment_order(self.subscription.id)

        self.assertEqual(result.pk, payment.pk)
        self.assertEqual(result.gateway_order_id, "order_current_account")
        gateway.create_order.assert_called_once()

    @override_settings(
        RAZORPAY_KEY_ID="expected-key-id",
        RAZORPAY_KEY_SECRET="expected-key-secret",
    )
    def test_gateway_uses_expected_configured_credentials(self):
        with patch("apps.billing.integrations.razorpay.razorpay.Client") as client:
            with self.assertLogs(
                "apps.billing.integrations.razorpay",
                level="INFO",
            ) as logs:
                RazorpayGateway()

        client.assert_called_once_with(
            auth=("expected-key-id", "expected-key-secret"),
        )
        self.assertIn("pid=", logs.output[0])
        self.assertIn("settings_module=", logs.output[0])
        self.assertIn("key_id=expected-key-id", logs.output[0])
        self.assertIn("secret_present=True", logs.output[0])
        self.assertIn("secret_length=19", logs.output[0])
        self.assertIn("credentials_match_settings=True", logs.output[0])
        self.assertNotIn("expected-key-secret", logs.output[0])

    @override_settings(
        RAZORPAY_KEY_ID="",
        RAZORPAY_KEY_SECRET="",
    )
    def test_gateway_rejects_missing_credentials(self):
        with self.assertRaises(ImproperlyConfigured):
            RazorpayGateway()

    @override_settings(
        RAZORPAY_KEY_ID="expected-key-id",
        RAZORPAY_KEY_SECRET="expected-key-secret",
    )
    def test_gateway_passes_paise_amount_and_currency_to_razorpay(self):
        client = Mock()
        client.order.create.return_value = {
            "id": "order_test_123",
            "amount": 49900,
            "currency": "INR",
        }
        payment = SimpleNamespace(
            amount=Decimal("499.00"),
            currency="INR",
            reference="payment-reference",
            subscription_id=1,
        )

        with patch(
            "apps.billing.integrations.razorpay.razorpay.Client",
            return_value=client,
        ):
            RazorpayGateway().create_order(payment)

        client.order.create.assert_called_once_with({
            "amount": 49900,
            "currency": "INR",
            "receipt": "payment-reference",
            "notes": {
                "payment_reference": "payment-reference",
                "subscription_id": "1",
            },
        })
