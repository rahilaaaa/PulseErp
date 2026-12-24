from django.conf import settings
from django.db import models
from django.utils import timezone


class CompanyModule(models.Model):

    class Status(models.TextChoices):
        INSTALLED = "installed", "Installed"
        UNINSTALLED = "uninstalled", "Uninstalled"

    class EntitlementType(models.TextChoices):
        FREE = "free", "Free"
        PAID = "paid", "Paid"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="installed_modules",
    )

    module_key = models.CharField(max_length=100)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.INSTALLED,
        db_index=True,
    )

    # Company-level activation state.
    is_enabled = models.BooleanField(default=False, db_index=True)

    # Snapshot of the entitlement granted when this installation was created.
    # This intentionally has no database FK to billing to keep app migrations
    # acyclic while preserving grandfathered free and paid installations.
    entitlement_type = models.CharField(
        max_length=10,
        choices=EntitlementType.choices,
        default=EntitlementType.FREE,
        db_index=True,
    )
    entitlement_subscription_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )
    entitlement_expires_at = models.DateTimeField(null=True, blank=True)

    installed_at = models.DateTimeField(default=timezone.now)

    uninstalled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    installed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="installed_company_modules",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "company_modules"
        ordering = ["module_key"]

        constraints = [
            models.UniqueConstraint(
                fields=["company", "module_key"],
                name="unique_company_module",
            ),
        ]

        indexes = [
            models.Index(
                fields=["company", "status"],
                name="company_module_status_idx",
            ),
            models.Index(
                fields=["company", "is_enabled"],
                name="company_module_enabled_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.company.name} - "
            f"{self.module_key} ({self.status}, "
            f"{'enabled' if self.is_enabled else 'disabled'})"
        )
