from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):

    company = models.ForeignKey(
        "companies.Company",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    event_type = models.CharField(max_length=60)
    module_key = models.CharField(max_length=40, default="core")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    # Relative frontend path of the record, for example /hrms/leave?request=4.
    link = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Stops a repeated event (for example a retried webhook) notifying twice.
    dedupe_key = models.CharField(max_length=200, null=True, blank=True, unique=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient", "company", "is_read", "-created_at"],
                name="notif_feed_idx",
            ),
        ]

    def __str__(self):
        return f"{self.event_type} -> {self.recipient_id}"


class NotificationPreference(models.Model):
    """A user's choice for one event type. Applies across all companies.

    A row exists only when the user changed the default.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    event_type = models.CharField(max_length=60)
    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notification_preferences"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_type"],
                name="unique_notification_preference",
            ),
        ]


class EmailOutbox(models.Model):
    """A notification email waiting to be sent, written in the same transaction as the event.

    Rows are the durable record of intent. A dispatcher claims them in short
    transactions, sends outside any database lock, and records the outcome.
    Email-only recipients have no Notification row, so deduplication uses this
    table's own unique key rather than the in-app feed.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_outbox",
    )
    company = models.ForeignKey(
        "companies.Company",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="email_outbox",
    )
    event_type = models.CharField(max_length=60)
    # Unique per recipient and notification key, so a repeated event queues one email.
    dedupe_key = models.CharField(max_length=220, null=True, blank=True, unique=True)
    # Content is needed only until delivery. It is blanked once the row is final.
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    # The claim token identifies the worker that holds the lease. Only that
    # worker may record the outcome, so a reclaimed row is not overwritten.
    claim_token = models.CharField(max_length=32, blank=True, default="")
    lease_expires_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notification_email_outbox"
        ordering = ["next_attempt_at", "pk"]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"], name="notif_outbox_due_idx"),
        ]
