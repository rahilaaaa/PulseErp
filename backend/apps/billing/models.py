
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.plugin_manager.models import ModuleCatalog


class ModuleSubscriptionPrice(models.Model):
    class Currency(models.TextChoices):
        INR = "INR", "Indian Rupee"

    module = models.OneToOneField(
        ModuleCatalog,
        on_delete=models.PROTECT,
        related_name="subscription_price",
    )

    monthly_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    yearly_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.INR,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "module_subscription_prices"
        ordering = ["module__name"]

        constraints = [
            models.CheckConstraint(
                condition=Q(monthly_price__gte=0),
                name="module_monthly_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(yearly_price__gte=0),
                name="module_yearly_price_nonnegative",
            ),
        ]

    def __str__(self):
        return f"{self.module.name} subscription pricing"


class CompanyModuleSubscription(models.Model):
    class BillingCycle(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        YEARLY = "yearly", "Yearly"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="module_subscriptions",
    )

    module = models.ForeignKey(
        ModuleCatalog,
        on_delete=models.PROTECT,
        related_name="company_subscriptions",
    )

    billing_cycle = models.CharField(
        max_length=10,
        choices=BillingCycle.choices,
    )

    # Snapshot of the price agreed at subscription creation.
    # Future pricing changes must not modify existing subscriptions.
    price_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        default="INR",
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    starts_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_module_subscriptions",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "company_module_subscriptions"
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["company", "status"],
                name="sub_company_status_idx",
            ),
            models.Index(
                fields=["module", "status"],
                name="sub_module_status_idx",
            ),
            models.Index(
                fields=["expires_at"],
                name="sub_expires_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(price_amount__gte=0),
                name="sub_price_nonnegative",
            ),
            models.UniqueConstraint(
                fields=["company", "module"],
                condition=Q(status="active"),
                name="unique_active_company_module_sub",
            ),
        ]

    def __str__(self):
        return (
            f"{self.company_id} - "
            f"{self.module.key} - {self.status}"
        )


class SubscriptionPayment(models.Model):
    class Kind(models.TextChoices):
        INITIAL = "initial", "Initial purchase"
        RENEWAL = "renewal", "Renewal"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    subscription = models.ForeignKey(
        CompanyModuleSubscription,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    kind = models.CharField(
        max_length=10,
        choices=Kind.choices,
        default=Kind.INITIAL,
        db_index=True,
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        default="INR",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    gateway = models.CharField(
        max_length=50,
        blank=True,
    )

    gateway_order_id = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        unique=True,
    )

    gateway_payment_id = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        unique=True,
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "subscription_payments"
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["subscription", "kind", "status"],
                name="payment_sub_status_idx",
            ),
            models.Index(
                fields=["created_at"],
                name="payment_created_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="payment_amount_nonnegative",
            ),
        ]

    def __str__(self):
        return f"{self.reference} - {self.status}"


class RazorpayWebhookEvent(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSING = "processing", "Processing"
        PROCESSED = "processed", "Processed"
        IGNORED = "ignored", "Ignored"
        FAILED = "failed", "Failed"

    event_id = models.CharField(max_length=150, unique=True)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.RECEIVED,
        db_index=True,
    )
    error = models.TextField(blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "razorpay_webhook_events"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["event_type", "status"],
                name="razorpay_event_type_status_idx",
            ),
            models.Index(
                fields=["created_at"],
                name="razorpay_event_created_idx",
            ),
        ]

    def __str__(self):
        return f"{self.event_id} - {self.status}"


class SubscriptionNotification(models.Model):
    class EventType(models.TextChoices):
        PAYMENT_SUCCESS = "payment_success", "Payment success"
        PAYMENT_FAILURE = "payment_failure", "Payment failure"
        RENEWAL_SUCCESS = "renewal_success", "Renewal success"
        EXPIRY_7_DAYS = "expiry_7_days", "Seven days before expiry"
        EXPIRY_3_DAYS = "expiry_3_days", "Three days before expiry"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    subscription = models.ForeignKey(
        CompanyModuleSubscription,
        on_delete=models.PROTECT,
        related_name="notifications",
    )
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    dedupe_key = models.CharField(max_length=200, unique=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "subscription_notifications"
        ordering = ["-created_at"]
