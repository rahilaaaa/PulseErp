
from django.conf import settings
from django.db import models


class ModuleCatalog(models.Model):
    class Status(models.TextChoices):
        COMING_SOON = "coming_soon", "Coming Soon"
        AVAILABLE = "available", "Available"
        DISABLED = "disabled", "Disabled"
        MAINTENANCE = "maintenance", "Maintenance"
        RETIRED = "retired", "Retired"

    key = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    version = models.CharField(max_length=50, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.COMING_SOON,
        db_index=True,
    )

    # Whether the plugin code is currently registered.
    is_registered = models.BooleanField(default=False)

    requires_subscription = models.BooleanField(default=False)

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_module_catalog_entries",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "module_catalog"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.status})"
